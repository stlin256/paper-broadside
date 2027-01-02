// The interactive diagrams and their static covers use the same coordinates.
export const visualAssets = {
  starvla: ["glass"],
  position: ["apple", "tea"],
  average: ["plates", "broom"],
  vote: ["gold"],
  mean: ["glass", "clipboard", "gold"],
};
export async function loadScene(id, resolve) {
  return Object.fromEntries(
    await Promise.all(
      visualAssets[id].map(async (key) => {
        const img = new Image();
        img.src = resolve("checks/" + key + ".webp");
        await img.decode();
        return [key, img];
      }),
    ),
  );
}
const rad = Math.PI / 180;
function ramp(f, a, b) {
  const u = Math.max(0, Math.min(1, (f - a) / (b - a)));
  return u * u * (3 - 2 * u);
}
function jump(f, a, b) {
  const u = Math.max(0, Math.min(1, (f - a) / (b - a)));
  return 4 * u * (1 - u);
}
function drawTools(c, id, art, f, value) {
  const go = (a, b) => ramp(f, a, b),
    pop = (a, b) => jump(f, a, b);
  const cycle = Math.sin(f * 0.124);
  const rotation = (x, y, a, fn) => {
    c.save();
    c.translate(x, y);
    c.rotate(a * rad);
    c.translate(-x, -y);
    fn();
    c.restore();
  };
  function piece(name, x, y, w, angle = 0, pivot = 0.74) {
    const im = art[name],
      h = (im.naturalHeight * w) / im.naturalWidth;
    rotation(x + w * 0.5, y - h * (1 - pivot), angle, () =>
      c.drawImage(im, x, y - h, w, h),
    );
  }
  function oval(x, y, w, h, color) {
    c.beginPath();
    c.ellipse(x, y, w, h, 0, 0, 2 * Math.PI);
    c.fillStyle = color;
    c.fill();
  }
  function ink(d, line, width = 5) {
    c.strokeStyle = line;
    c.lineWidth = width;
    c.stroke(new Path2D(d));
  }
  function sparkle(x, y, r, age, fill = "#ffcb38") {
    if (age <= 0) return;
    c.save();
    c.translate(x, y);
    c.scale(r * age, r * age);
    c.rotate(age * 0.26);
    const p = new Path2D(
      "M0 -1 Q.1 -.08 .76 0 Q.12 .08 0 1 Q-.08 .1 -.76 0 Q-.12 -.1 0 -1",
    );
    c.lineWidth = 0.06;
    c.fillStyle = fill;
    c.fill(p);
    c.strokeStyle = "#76491e";
    c.stroke(p);
    c.restore();
  }
  function shine(x, y, r, t) {
    if (t <= 0 || t >= 1) return;
    c.save();
    c.beginPath();
    c.arc(x, y, r, 0, 2 * Math.PI);
    c.clip();
    const pos = x - 1.6 * r + 3.2 * r * t;
    c.strokeStyle = "rgba(255,255,255,.84)";
    c.lineWidth = r * 0.24;
    c.beginPath();
    c.moveTo(pos - 0.5 * r, y + r);
    c.lineTo(pos + 0.5 * r, y - r);
    c.stroke();
    c.restore();
  }
  const shadow = (x, y, w) => oval(x, y, w, 16, "rgba(65,47,18,.13)");
  c.save();
  c.lineCap = "round";
  c.lineJoin = "round";
  c.imageSmoothingQuality = "high";
  if (id === "starvla") {
    const look = pop(10, 58) - 0.27 * pop(62, 90);
    const x = 253 + 120 * look,
      y = 746 - 107 * look;
    piece("glass", x, y, 672, -6 + 9 * look, 0.38);
    shine(x + 229, y - 441, 152, go(33, 52));
    sparkle(x + 462, y - 526, 48, pop(50, 80) + 0.34);
    sparkle(x + 508, y - 448, 26, pop(56, 82));
  }
  if (id === "position") {
    // The scale is 3 canvas pixels per unit along both axes.
    const cupX = 804,
      cupY = 615,
      ax = 444;
    const ay = cupY - 3 * value * go(9, 44) - 9 * pop(42, 53);
    c.setLineDash([12, 14]);
    ink("M" + ax + " " + ay + "V" + cupY + "H" + cupX, "#978c75", 4);
    c.setLineDash([]);
    ink("M" + ax + " " + ay + "L" + cupX + " " + cupY, "#c9953a", 6);
    shadow(cupX, cupY + 106, 129);
    piece("tea", cupX - 136, cupY + 103, 272);
    for (let n = 0; n < 3; n++) {
      const u = ((f + 15 * n) % 45) / 45,
        x = cupX - 60 + 41 * n,
        y = 508 - 84 * u;
      ink(
        "M" +
          x +
          " " +
          y +
          "q" +
          18 * Math.cos(f * 0.2 + n) +
          " -20 0 -45 t0 -30",
        "rgba(144,124,99," + Math.sin(u * Math.PI) * 0.58 + ")",
        7,
      );
    }
    shadow(ax, 730, 104 - 24 * go(12, 46));
    piece("apple", ax - 100, ay + 119, 200, 4 * cycle);
    sparkle(584, ay - 74, 35, pop(44, 66) + 0.45 * go(85, 103));
    sparkle(613, ay - 25, 21, pop(50, 72) + 0.55 * go(90, 108));
  }
  if (id === "average") {
    const sweep = Math.sin(f * 0.18) * go(4, 12) * (1 - go(70, 94));
    shadow(361, 678, 185);
    shadow(812, 683, 207);
    piece(
      "broom",
      180 + 32 * sweep,
      675 - 8 * Math.abs(sweep),
      357,
      9 * sweep - 8,
      0.16,
    );
    piece(
      "plates",
      619,
      684 - 57 * pop(29, 53) - 16 * pop(54, 64),
      395,
      -3 * pop(28, 54),
    );
    for (let j = 0; j < 4; j++) {
      const t = go(j * 4 + 24, j * 4 + 45);
      const x = 659 + j * 102,
        y = 178 + Math.pow(1 - t, 2) * 60;
      c.save();
      c.globalAlpha = t;
      c.beginPath();
      c.roundRect(x - 30, y - 30, 60, 60, 12);
      c.fillStyle = j < value ? "#d4ebbe" : "#fffcf1";
      c.fill();
      c.lineWidth = 5;
      c.strokeStyle = "#514a36";
      c.stroke();
      if (j < value)
        ink("M" + (x - 15) + " " + y + "l11 13 23 -31", "#456537", 8);
      c.restore();
    }
    sparkle(1027, 379, 42, pop(19, 50) + 0.41);
    sparkle(622, 410, 29, pop(47, 69) + 0.72);
    for (let n = 0; n < 3; n++) {
      const v = ((f + n * 9) % 35) / 35;
      oval(
        254 - v * 99,
        690 - 32 * Math.sin(v * Math.PI),
        9 * (1 - v),
        6 * (1 - v),
        "#ac9b73",
      );
    }
  }
  if (id === "vote") {
    const lift = 72 * pop(15, 50) + 20 * pop(50, 69);
    shadow(610, 688, 185);
    piece("gold", 340, 656 - lift, 535, -8 + 16 * pop(20, 56), 0.5);
    sparkle(881, 196, 68, pop(16, 52) + 0.72);
    sparkle(316, 434, 52, pop(46, 79) + 0.65);
    sparkle(923, 501, 43, pop(51, 94) + 0.48);
  }
  if (id === "mean") {
    c.save();
    c.translate(-227, 0);
    const slide = go(0, 17);
    c.save();
    c.translate(114 * (1 - slide), 8 * cycle);
    rotation(889, 419, 7 + 5 * (1 - slide), () => {
      piece("clipboard", 648, 697, 474);
      c.save();
      c.translate(889, 426);
      c.rotate(-13 * rad);
      // VSI-Bench, Table 1, frequency baseline. The sixth score is variable.
      for (let i = 0; i < 8; i++) {
        const height =
          ([621, 320, 299, 331, 251, value, 284, 252][i] / 650) *
          231 *
          go(9 + 4 * i, 28 + 4 * i);
        if (height > 0) {
          c.fillStyle = i === 5 ? "#e19d34" : "#6793ad";
          c.beginPath();
          c.roundRect(-141 + i * 36, 80 - height, 26, height, 4);
          c.fill();
        }
      }
      ink("M-148 85H146 M-146 122H69 M-146 153H-12", "#7d6d52", 6);
      c.restore();
    });
    c.restore();
    const bounce = go(48, 61) + 0.18 * pop(58, 68);
    if (bounce)
      piece(
        "gold",
        1030 - 68 * bounce,
        143 + 66 * bounce,
        136 * bounce,
        14 + 32 * (1 - bounce),
      );
    sparkle(1125, 212, 22, pop(65, 90) + 0.45);
    c.restore();
    const scan = pop(15, 80);
    const x = 206 + 100 * scan;
    piece("glass", x, 719 - 40 * scan, 352, -14 + 9 * scan, 0.33);
    shine(x + 118, 483 - 40 * scan, 76, go(24, 43));
  }
  c.restore();
}
export function drawScene(g, id, art, frame, value) {
  g.clearRect(0, 0, 1200, 800);
  drawTools(g, id, art, frame, value);
}
