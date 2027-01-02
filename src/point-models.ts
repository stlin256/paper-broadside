// Coordinates are in hundredths of the projection unit. Sweep tubing along
// paths in the face plane, retaining the round cross section and depth of
// every piece. Gallery and detail views sample the same model at two pitches.
type XY = [number, number];
type Point = [x: number, y: number, z: number, part: number];
const { cos, sin, PI } = Math;
const tau = 2 * PI;

function arc(x: number, y: number, rx: number, ry: number, start = 0, end = 360) {
  const n = Math.ceil(Math.abs(end - start) / 9);
  return Array.from({ length: n + 1 }, (_, i): XY => {
    const a = ((start + ((end - start) * i) / n) * PI) / 180;
    return [x + rx * cos(a), y + ry * sin(a)];
  });
}

function curve([x, y]: XY, [cx, cy]: XY, [dx, dy]: XY, [ex, ey]: XY) {
  return Array.from({ length: 17 }, (_, i): XY => {
    const u = i / 16, v = 1 - u;
    const cubic = (a: number, b: number, c: number, d: number) =>
      v ** 3 * a + 3 * v * u * (v * b + u * c) + u ** 3 * d;
    return [cubic(x, cx, dx, ex), cubic(y, cy, dy, ey)];
  });
}

function box(x: number, y: number, w: number, h: number, r: number): XY[] {
  return [
    ...arc(x + w - r, y + r, r, r, -90, 0),
    ...arc(x + w - r, y + h - r, r, r, 0, 90),
    ...arc(x + r, y + h - r, r, r, 90, 180),
    ...arc(x + r, y + r, r, r, 180, 270),
    [x + w - r, y],
  ];
}

export function model(code: string, spacing: number) {
  const points: Point[] = [];
  let part = 0;
  // Space the samples by distance, including across short curve segments.
  function tube(path: XY[], radius = 5, z = 0) {
    const sides = Math.max(3, Math.round((tau * radius) / spacing));
    let offset = 0;
    for (let k = 1; k < path.length; k++) {
      const [x, y] = path[k - 1];
      const dx = path[k][0] - x, dy = path[k][1] - y;
      const length = Math.hypot(dx, dy);
      if (!length) continue;
      for (; offset < length; offset += spacing) {
        const phase = points.length * 2.399963;
        for (let j = 0; j < sides; j++) {
          const angle = (tau * j) / sides + phase;
          const lateral = radius * cos(angle);
          const u = offset + 0.28 * spacing * sin(points.length * 31.17);
          points.push([
            x + (dx * u - dy * lateral) / length,
            y + (dy * u + dx * lateral) / length,
            z + radius * sin(angle),
            part,
          ]);
        }
      }
      offset -= length;
    }
  }
  function ball(x: number, y: number, r: number, z = 0, ry = r) {
    const n = Math.ceil((2 * tau * r * ry) / spacing ** 2);
    for (let i = 0; i < n; i++) {
      const v = (2 * (i + 0.5)) / n - 1;
      const radius = r * Math.sqrt(1 - v * v);
      points.push([x + radius * cos(i * 2.399963), y + v * ry, z + radius * sin(i * 2.399963), part]);
    }
  }
  function line(x: number, y: number, x2: number, y2: number, radius = 5, z = 0) {
    tube([[x, y], [x2, y2]], radius, z);
  }
  function joint(x: number, y: number, radius: number) {
    tube(arc(x, y, radius, radius), radius * 0.27, 6);
    ball(x, y, radius * 0.4, 10);
  }

  switch (code) {
    case "17": // Program on a desktop display.
      tube(box(-128, -90, 256, 148, 14), 6);
      for (const s of [-1, 1]) {
        tube([[43*s, -56], [85*s, -24], [43*s, 8]], 7, 9);
        line(20*s, 57, 26*s, 88, 5, -10);
      }
      line(14, -67, -14, 16, 6, 9);
      line(-126, 32, 126, 32, 4);
      line(-65, 91, 65, 91, 6);
      break;
    case "22": { // Spur gear with a keyed hub.
      const gear: XY[] = [];
      for (let i = 0; i < 10; i++) {
        for (const [offset, r] of [[-0.5, 76], [-0.27, 76], [-0.18, 99], [0.18, 99], [0.27, 76], [0.5, 76]]) {
          const a = (i + offset) * tau / 10;
          gear.push([r * cos(a), r * sin(a)]);
        }
      }
      tube(gear, 6, 3);
      tube(arc(0, 0, 38, 38), 7, 9);
      for (let i = 0; i < 6; i++) {
        const a = i * tau / 6;
        line(40*cos(a), 40*sin(a), 74*cos(a), 74*sin(a), 3.5, -9);
      }
      break;
    }
    case "27": // Heart and ECG trace.
      for (const s of [-1, 1]) {
        tube([
          ...curve([0, -55], [48*s, -134], [151*s, -71], [96*s, 6]),
          ...curve([96*s, 6], [76*s, 38], [24*s, 75], [0, 94]),
        ], 7);
      }
      tube([[-129, 2], [-54, 2], [-34, -24], [-14, 38], [11, -50],
        [33, 22], [49, 2], [129, 2]], 5, 19);
      break;
    case "13": { // Two interwoven DNA strands and paired bases.
      const helix = (t: number, s: number): XY => {
        const x = t * 118, y = 46 * sin(t * PI * 1.45) * s;
        return [x * 0.91 + y * 0.42, y * 0.91 - x * 0.42];
      };
      for (const s of [-1, 1]) {
        for (let i = -48; i < 48; i++) {
          const t = i / 48;
          tube([helix(t, s), helix(t + 1/48, s)], 6, 26 * s * cos(t * PI * 1.45));
        }
      }
      for (let i = -10; i <= 10; i++) tube([helix(i/10, -1), helix(i/10, 1)], 3, -4);
      break;
    }
    case "20": // Growth chart.
      line(-122, 88, 123, 88, 5);
      for (const [x, y] of [[-93, 42], [-32, 2], [29, 20], [90, -36]])
        tube([[x - 17, 86], [x - 17, y], [x + 17, y], [x + 17, 86]], 5);
      tube([[-117, 15], [-39, -48], [24, -18], [109, -92]], 6, 12);
      tube([[54, -90], [110, -94], [101, -38]], 6, 12);
      break;
    case "33": // A group of people, arranged in two planes.
      for (const s of [-1, 1]) {
        tube(arc(81*s, -22, 26, 26), 5.5, -21);
        tube(curve([59*s, 21], [109*s, 0], [139*s, 44], [133*s, 71]), 6, -21);
        line(133*s, 71, 84*s, 71, 6, -21);
      }
      tube(arc(0, -51, 37, 37), 7, 15);
      tube([...arc(0, 80, 65, 65, 180, 360), [65, 89], [-65, 89], [-65, 80]], 7, 15);
      break;
    case "14":
      tube([[-46, -48], ...arc(-32, -78, 14, 14, 180, 270), ...arc(32, -78, 14, 14, 270, 360), [46, -48]], 7, -14);
      tube(box(-120, -50, 240, 138, 12), 7);
      for (const s of [-1, 1]) tube([[120*s, -22], [107*s, 7], [23*s, 21]], 6, 9);
      tube(box(-21, 2, 42, 37, 6), 5, 14);
      break;
    case "19": // Planet with a tilted equator and orbital path.
      tube(arc(0, 0, 83, 83), 6);
      tube(arc(0, 0, 41, 83), 4);
      for (const y of [-43, 43]) tube(arc(0, y, 70, 13, 0, 180), 3.5, 12);
      tube(arc(0, 0, 142, 26, -44, 225).map(([x, y]) => [x*.94+y*.34, y*.94-x*.34]), 4, 20);
      ball(114, -58, 10, 20);
      break;
    case "24": // A microbe with surface proteins.
      tube(arc(0, 0, 66, 66), 6);
      for (let i = 0; i < 12; i++) {
        const a = (i + .5) * tau / 12;
        line(66*cos(a), 66*sin(a), 94*cos(a), 94*sin(a), 4);
        ball(95*cos(a), 95*sin(a), 9, 4);
      }
      for (const [x, y, r] of [[-25, -21, 12], [22, -17, 8], [11, 22, 14], [-30, 22, 6]])
        tube(arc(x, y, r, r), 4, 16);
      break;
    case "28": // Neuron with dendrites and a myelinated axon.
      tube(arc(-44, 0, 31, 31), 6);
      ball(-44, 0, 12, 7);
      for (const s of [-1, 1]) {
        tube([[-68, s*19], [-97, s*32], [-116, s*67]], 5);
        line(-98, s*32, -136, s*29, 4);
        tube([[-45, s*29], [-58, s*65], [-50, s*97]], 5);
        line(-58, s*65, -83, s*87, 4);
        tube([[-23, s*21], [4, s*45], [37, s*57]], 5);
        line(5, s*46, 12, s*83, 4);
        tube([[94, 0], [114, s*29], [140, s*36]], 4, 5);
        line(114, s*29, 116, s*58, 4);
      }
      line(-12, 0, 111, 0, 4);
      for (const x of [10, 45, 80]) line(x-10, 0, x+10, 0, 10, 4);
      break;
    case "35":
      for (const s of [-1, 1]) {
        tube([
          ...curve([0, -72], [62*s, -114], [113*s, -70], [79*s, -2]),
          ...curve([79*s, -2], [65*s, 26], [73*s, 67], [50*s, 89]),
          ...curve([50*s, 89], [21*s, 114], [34*s, 1], [0, 6]),
        ], 7);
      }
      tube(curve([-57, -28], [-62, -46], [-48, -56], [-34, -55]), 5, 15);
      break;
    case "formula":
    case "26":
      tube([[74, -55], [74, -88], [-75, -88], [9, 0], [-75, 88], [74, 88], [74, 55]], 9);
      break;
    case "pending":
    case "other":
      tube(box(-79, -94, 158, 188, 15), 6);
      tube([...arc(0, -23, 32, 32, -180, 32), [0, 19], [0, 31]], 7, 12);
      ball(0, 59, 9, 12);
      break;
    case "cs.CL": // Two speakers, with the reply tucked behind the first bubble.
      tube([
        [-48, -44], ...arc(-25, -64, 23, 23, 180, 270),
        ...arc(102, -64, 23, 23, -90, 0), ...arc(102, 0, 23, 23, 0, 90),
        [94, 23], [96, 53], [58, 23], [34, 23],
      ], 5.5, -20);
      line(-10, -61, 91, -61, 4, -17);
      line(56, -34, 92, -34, 4, -17);
      tube([
        [-83, 58], ...arc(-103, 36, 22, 22, 90, 180),
        ...arc(-103, -22, 22, 22, 180, 270), ...arc(12, -22, 22, 22, -90, 0),
        ...arc(12, 36, 22, 22, 0, 90), [-40, 58], [-85, 92], [-83, 55],
      ], 7, 9);
      for (const x of [-84, -46, -8]) ball(x, 6, 10, 14);
      break;

    case "cs.RO": // A two-link industrial arm with a hinged gripper and workpiece.
      tube(box(-130, 78, 116, 19, 8), 6);
      tube([[-109, 75], [-96, 42], [-92, 39]], 8, -7);
      line(-48, 40, -36, 76, 8, -7);
      joint(-72, 36, 23);
      line(-60, 12, -28, -52, 16, -8);
      joint(-17, -73, 20);
      line(5, -65, 60, -44, 13, -6);
      joint(76, -38, 14);
      line(76, -21, 76, -4, 8);
      line(54, -5, 98, -5, 6, 3);
      tube(box(60, 46, 32, 32, 3), 4, -8);
      for (const side of [-1, 1]) {
        part = side;
        tube([[76 + side * 13, -5], [76 + side * 38, 17], [76 + side * 26, 55]], 6.5, 7);
      }
      break;

    case "cs.CV": // An eye inside a camera's autofocus brackets.
      for (const s of [-1, 1]) {
        tube(curve([-115, 0], [-39, 93 * s], [39, 93 * s], [115, 0]), 6);
        for (const d of [-1, 1])
          tube([[84 * d, 85 * s], [134 * d, 85 * s], [134 * d, 44 * s]], 4.5, -16);
      }
      part = 1;
      tube(arc(0, 0, 47, 47), 5, 12);
      for (let i = 0; i < 36; i++) {
        const a = (tau * i) / 36;
        line(28 * cos(a), 28 * sin(a), 40 * cos(a), 40 * sin(a), 1.6, 10);
      }
      ball(0, 0, 20, 21);
      break;

    case "cs.LG": { // A feed-forward neural network with two hidden layers.
      const layers = [[-52, 0, 52], [-87, -29, 29, 87], [-60, 0, 60], [-32, 32]];
      layers.forEach((nodes, i) => {
        const x = -117 + i * 78;
        for (const y of nodes) {
          ball(x, y, 13, 10);
          for (const ny of layers[i + 1] ?? []) line(x, y, x + 78, ny, 1.7, -18);
        }
      });
      break;
    }
    case "cs.AI": // Brain contours and branching circuit traces.
      for (const s of [-1, 1]) {
        const outline: XY[] = [
          ...curve([8, -65], [8, -104], [56, -106], [63, -71]),
          ...curve([63, -71], [92, -73], [106, -47], [99, -23]),
          ...curve([99, -23], [131, -4], [120, 39], [97, 41]),
          ...curve([97, 41], [99, 59], [85, 76], [64, 76]),
          ...curve([64, 76], [49, 107], [8, 99], [8, 68]),
          [8, -65],
        ];
        tube(outline.map(([x, y]) => [x * s, y]), 6);
      }
      tube(curve([-63, -72], [-58, -40], [-36, -59], [-34, -27]), 5, 12);
      tube(curve([-100, -23], [-64, -36], [-61, -1], [-76, 12]), 5, 9);
      tube(curve([-98, 42], [-60, 18], [-34, 55], [-65, 77]), 5, 8);
      tube(curve([-8, 6], [-49, -11], [-51, 16], [-39, 35]), 5, 14);
      for (const s of [-1, 1]) {
        tube([[8, s * 28], [32, s * 28], [54, s * 46]], 4, 8);
        ball(58, s * 48, 9, 8);
      }
      line(8, 0, 77, 0, 4, 8);
      ball(77, 0, 10, 8);
      break;

    case "eess.AS": // Studio microphone and sound waves.
      tube(box(-38, -96, 76, 125, 37), 7, 8);
      for (const y of [-63, -41, -19]) line(-22, y, 22, y, 4.5, 14);
      tube([[-65, -23], ...arc(0, -8, 65, 65, 180, 0), [65, -23]], 6, -6);
      line(0, 56, 0, 91, 7);
      line(-41, 92, 41, 92, 6);
      for (const a of [0, 180])
        for (const r of [89, 117]) tube(arc(0, -32, r, r, a - 22, a + 22), 4.5, -15);
      break;

    case "cs.SD": { // A time-domain waveform.
      const peaks = [7, 16, 36, 63, 42, 19, 31, 72, 99, 67, 36, 17, 35, 62, 40, 18, 7];
      peaks.forEach((peak, i) => {
        const x = (i - 8) * 17;
        line(x, -peak, x, peak, 5.8, 12 * cos(i * 0.68));
      });
      break;
    }
    case "cs.SE": // A main branch and a feature branch merging back into it.
      for (const y of [-79, 0, 79]) tube(arc(-64, y, 19, 19), 6, 5);
      for (const s of [-1, 1]) {
        line(-64, 19 * s, -64, 60 * s, 6);
        tube(curve([-45, 79 * s], [9, 79 * s], [3, 48 * s], [46, 48 * s]), 6, -7);
        tube(arc(65, 48 * s, 19, 19), 6, 6);
      }
      line(65, -29, 65, 29, 6);
      break;
    case "cs.AR": // Processor package, die and pins.
      tube(box(-73, -73, 146, 146, 11), 7);
      tube(box(-43, -43, 86, 86, 6), 5, 13);
      for (const s of [-1, 1])
        for (let i = -2; i <= 2; i++) {
          line(s * 75, i * 26, s * 111, i * 26, 5, -8);
          line(i * 26, s * 75, i * 26, s * 105, 5, -8);
        }
      ball(-22, -22, 7, 14);
      break;
    case "cs.CR": // Padlock with a recessed keyhole.
      tube([[-51, -11], ...arc(0, -42, 51, 51, 180, 360), [51, -11]], 10, -10);
      tube(box(-83, -12, 166, 105, 16), 8, 7);
      ball(0, 30, 16, 14);
      line(0, 39, 0, 67, 7, 15);
      break;
    case "cs.CY": // People on a shared screen.
      tube(box(-124, -87, 248, 144, 14), 6, -12);
      line(0, 59, 0, 89, 8, -10);
      line(-52, 90, 52, 90, 6, -10);
      for (const s of [-1, 0, 1]) {
        const x = s * 67, y = s ? -22 : -35;
        ball(x, y, s ? 15 : 20, s ? 0 : 15);
        tube(arc(x, 31, s ? 25 : 32, s ? 26 : 34, 180, 360), 6, s ? 0 : 12);
      }
      break;
    case "cs.DC": // Three server nodes connected to a common bus.
      line(-101, 76, 101, 76, 4, -8);
      for (const x of [-101, 0, 101]) {
        line(x, 27, x, 76, 4, -8);
        ball(x, 76, 10, 0);
        for (const y of [-77, -19]) {
          tube(box(x - 39, y, 78, 46, 8), 5);
          ball(x - 20, y + 23, 6, 7);
          line(x, y + 23, x + 23, y + 23, 3, 7);
        }
      }
      break;
    case "cs.PL":
      for (const s of [-1, 1])
        tube([[s * 72, -55], [s * 134, 0], [s * 72, 55]], 10);
      line(32, -93, -32, 93, 10, 13);
      break;
    case "cs.SI": { // Communities linked by a few bridge nodes.
      const nodes = [
        [-130, -15, 12], [-80, -78, 15], [-64, 7, 22], [-102, 77, 11],
        [-11, 71, 14], [10, -43, 16], [74, 11, 21], [108, -73, 12], [126, 70, 14],
      ];
      for (const [i, j] of [[0,1],[0,2],[0,3],[1,2],[1,5],[2,3],[2,4],[2,5],[3,4],[4,6],[5,6],[5,7],[6,7],[6,8],[7,8]]) {
        const [x, y] = nodes[i], [u, v] = nodes[j];
        line(x, y, u, v, 2.3, -10);
      }
      for (const [x, y, r] of nodes) ball(x, y, r, r - 10);
      break;
    }
    case "physics.ao-ph": // Sun, cloud bank and travelling ocean waves.
      tube(arc(61, -44, 30, 30), 5, -18);
      for (let i = 0; i < 6; i++) {
        const a = (i - 4) * PI / 6;
        line(61 + 43 * cos(a), -44 + 43 * sin(a), 61 + 59 * cos(a), -44 + 59 * sin(a), 4, -18);
      }
      tube([
        ...arc(-90, -13, 28, 28, 90, 265), ...arc(-44, -35, 47, 45, 188, 352),
        ...arc(8, -13, 28, 28, 273, 450), [-90, 15],
      ], 5.5);
      part = 1;
      for (const y of [47, 80])
        tube(Array.from({length: 65}, (_, i) => [-132 + i * 4.125, y]), 5, 8);
      break;

    case "gauge":
      tube(arc(0, 22, 111, 111, 150, 390), 7);
      for (let i = 0; i <= 8; i++) {
        const a = (i + 5) * PI / 6;
        line(71 * cos(a), 22 + 71 * sin(a), 93 * cos(a), 22 + 93 * sin(a), 4);
      }
      ball(0, 22, 14, 10);
      line(-65, 79, 65, 79, 5);
      part = 1;
      line(0, 22, 58, -36, 6, 12);
      break;
    case "checklist":
      tube(box(-88, -91, 176, 182, 14), 6);
      for (const y of [-54, 0, 54]) {
        tube([[-67, y], [-55, y + 12], [-32, y - 14]], 5, 10);
        line(-12, y, 64, y, 5);
      }
      break;
    case "chart":
      tube([[-112, -89], [-112, 83], [123, 83]], 5);
      for (const [x, y] of [[-70, 16], [0, -15], [70, -78]])
        tube(box(x - 18, y, 36, 79 - y, 5), 5, 7);
      break;
    case "database":
      tube(arc(0, -66, 98, 30), 6);
      for (const y of [-23, 21, 65]) tube(arc(0, y, 98, 30, 0, 180), 5, 10);
      for (const x of [-98, 98]) line(x, -66, x, 65, 6);
      break;
    case "repeat":
      for (const a of [0, 180]) {
        const s = a ? -1 : 1;
        tube(arc(0, 0, 92, 92, a + 5, a + 155), 8);
        tube([[-98 * s, 84 * s], [-84 * s, 39 * s], [-40 * s, 57 * s]], 8, 6);
      }
      break;
    case "table":
      tube(box(-112, -84, 224, 168, 12), 6);
      for (const y of [-41, 0, 42]) line(-112, y, 112, y, 4);
      for (const x of [-42, 38]) line(x, -41, x, 84, 4);
      line(-86, -62, 4, -62, 5, 6);
      break;
    case "folder":
      tube([[-112, -22], [-112, -81], [-39, -81], [-10, -50], [106, -50], [106, -22]], 7, -15);
      tube(box(-115, -21, 230, 106, 12), 7, 9);
      line(-34, 11, 34, 11, 5, 13);
      break;
    default:
      ball(0, 0, 88);
  }
  return points;
}
