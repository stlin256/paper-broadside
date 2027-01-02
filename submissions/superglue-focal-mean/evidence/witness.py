"""AST witness for SuperGlue's focal-length threshold path.
Only Python's standard library is imported.  The dependency boundary is replaced
with deterministic recording objects, while the upstream function body is
fetched, hash-checked, parsed, compiled, and executed unchanged.
"""
import ast
import hashlib
import urllib.request

SOURCE_URL = (
    "https://raw.githubusercontent.com/magicleap/"
    "SuperGluePretrainedNetwork/ddcf11f42e7e0732a0c4607648f9448ea8d73590/"
    "models/utils.py"
)
EXPECTED_SHA256 = "6563520230a07e62a3332e7b3aba605caa238383b6d38a03bec88ec6b13f5b60"


def fetch_source():
    with urllib.request.urlopen(SOURCE_URL, timeout=30) as response:
        source = response.read()
    digest = hashlib.sha256(source).hexdigest()
    if digest != EXPECTED_SHA256:
        raise AssertionError(f"source sha256 mismatch: {digest}")
    return source.decode("utf-8")


class TinyVector:
    def __init__(self, values):
        self.values = list(values)

    def __getitem__(self, key):
        if key is None:
            return self
        return self.values[key]


class TinyMatrix:
    def __init__(self, rows):
        self.rows = [list(row) for row in rows]

    def __getitem__(self, key):
        if isinstance(key, tuple) and all(isinstance(part, list) for part in key):
            row_ids, col_ids = key
            return TinyVector(self.rows[r][c] for r, c in zip(row_ids, col_ids))
        if isinstance(key, tuple):
            row, col = key
            return self.rows[row][col]
        return self.rows[key]


class TinyPoints:
    def __init__(self, count):
        self.count = count

    def __len__(self):
        return self.count

    def __sub__(self, _other):
        return self

    def __truediv__(self, _other):
        return self


class TinyMask:
    def ravel(self):
        return self

    def __gt__(self, _other):
        return [True] * 5


class TinyEssential:
    def __len__(self):
        return 3


class NumpyBoundary:
    float32 = object()

    @staticmethod
    def mean(values):
        return sum(values) / len(values)

    @staticmethod
    def eye(_size):
        return TinyEssential()

    @staticmethod
    def split(value, _sections):
        return [value]


class Cv2Boundary:
    RANSAC = object()

    def __init__(self):
        self.thresholds = []

    def findEssentialMat(self, _kpts0, _kpts1, _camera, threshold, prob, method):
        self.thresholds.append(threshold)
        return TinyEssential(), TinyMask()

    @staticmethod
    def recoverPose(_essential, _kpts0, _kpts1, _camera, _distance, mask):
        return 5, object(), TinyTranslation(), None


class TinyTranslation:
    def __getitem__(self, key):
        if isinstance(key, tuple):
            return 0.0
        return self


def extract_estimate_pose(source):
    tree = ast.parse(source, filename="models/utils.py")
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "estimate_pose"
    )
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"np": NumpyBoundary(), "cv2": Cv2Boundary()}
    exec(compile(module, "models/utils.py", "exec"), namespace)
    return namespace["estimate_pose"], namespace["cv2"]


def run_case(function, cv2_boundary, focal_values):
    fx0, fy0, fx1, fy1 = focal_values
    K0 = TinyMatrix([[fx0, 0, 0], [0, fy0, 0], [0, 0, 1]])
    K1 = TinyMatrix([[fx1, 0, 0], [0, fy1, 0], [0, 0, 1]])
    function(TinyPoints(5), TinyPoints(5), K0, K1, 1.0)
    code_threshold = cv2_boundary.thresholds[-1]
    expected_mean = (fx0 + fy0 + fx1 + fy1) / 4.0
    expected_threshold = 1.0 / expected_mean
    return code_threshold, expected_threshold


def main():
    source = fetch_source()
    function, cv2_boundary = extract_estimate_pose(source)

    normal = run_case(function, cv2_boundary, (500.0, 500.0, 500.0, 500.0))
    equal_diag = run_case(function, cv2_boundary, (100.0, 200.0, 300.0, 400.0))
    trigger = run_case(function, cv2_boundary, (100.0, 200.0, 300.0, 900.0))
    swapped = run_case(function, cv2_boundary, (300.0, 900.0, 100.0, 200.0))

    print("source_sha256=" + EXPECTED_SHA256)
    print("normal_500_code_threshold=%.12f" % normal[0])
    print("normal_500_four_term_threshold=%.12f" % normal[1])
    print("equal_diag_100_200_300_400_code_threshold=%.12f" % equal_diag[0])
    print("equal_diag_100_200_300_400_four_term_threshold=%.12f" % equal_diag[1])
    print("trigger_100_200_300_900_code_threshold=%.12f" % trigger[0])
    print("trigger_100_200_300_900_four_term_threshold=%.12f" % trigger[1])
    print("trigger_absolute_delta=%.12f" % abs(trigger[0] - trigger[1]))
    print("swapped_300_900_100_200_code_threshold=%.12f" % swapped[0])
    print("swapped_300_900_100_200_four_term_threshold=%.12f" % swapped[1])
    assert abs(normal[0] - normal[1]) < 1e-15
    assert abs(equal_diag[0] - equal_diag[1]) < 1e-15
    assert abs(trigger[0] - 1.0 / 500.0) < 1e-15
    assert abs(swapped[0] - 1.0 / 250.0) < 1e-15
    assert abs(trigger[1] - 1.0 / 375.0) < 1e-15
    assert abs(swapped[1] - 1.0 / 375.0) < 1e-15
    print("result=equal_when_fx0_plus_fy1_equals_fy0_plus_fx1_and_asymmetric_on_swap")


if __name__ == "__main__":
    main()
