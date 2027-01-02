"""Run the unmodified TF-Slim MobileNet implementation with alternative arguments."""
import hashlib
import importlib.util
import os
from pathlib import Path
import sys

os.environ["TF_USE_LEGACY_KERAS"] = "1"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
import tensorflow.compat.v1 as tf

tf.disable_eager_execution()


def load_model(path):
    expected = "9e6e4a766cf8d25b6254e5ff7cc0a044288be1334b12b2398009572afdeb1193"
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Check the upstream commit and use original LF line endings")
    spec = importlib.util.spec_from_file_location("mobilenet_v1", path)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    return model


def run(model, label, last_stride=None, output_stride=None):
    with tf.Graph().as_default() as graph:
        tf.set_random_seed(123)
        x = tf.zeros([1, 224, 224, 3])
        defs = None
        if last_stride is not None:
            defs = list(model.MOBILENETV1_CONV_DEFS)
            defs[-1] = defs[-1]._replace(stride=last_stride)
        if output_stride is None:
            last, endpoints = model.mobilenet_v1(x, conv_defs=defs, is_training=False)
        else:
            last, endpoints = model.mobilenet_v1_base(
                x, conv_defs=defs, output_stride=output_stride)
        names = ["Conv2d_12_pointwise", "Conv2d_13_depthwise", "Conv2d_13_pointwise"]
        conv_ops = [op for op in graph.get_operations()
                    if op.type in ("DepthwiseConv2dNative", "Conv2D")]
        macs = sum(op.outputs[0].shape[1] * op.outputs[0].shape[2] *
                   op.inputs[1].shape.num_elements() for op in conv_ops)
        with tf.Session() as sess:
            sess.run(tf.global_variables_initializer())
            values = sess.run([endpoints[name] for name in names] + [last])
        shapes = [list(v.shape[1:]) for v in values]
        print(label, "shapes", shapes, "conv_count", len(conv_ops), "MAC", macs)


if __name__ == "__main__":
    implementation = load_model(Path(sys.argv[1]))
    print("tensorflow", tf.__version__)
    run(implementation, "default")
    run(implementation, "table1_s2", last_stride=2)
    run(implementation, "base_only_s2_cap32", last_stride=2, output_stride=32)
