"""在作者锁定的 Keras 2.15.0 下，直接运行公开代码的 get_auc() 计算步骤。预测值都是投稿人自设的示例，不是论文的预测，也没有用到病人数据。

环境：Python 3.11，pip install tensorflow-cpu==2.15.0 scikit-learn==1.3.2
运行：python keras_run.py > keras_run.txt
"""
import importlib.metadata as md
import os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import OneHotEncoder
from tensorflow import keras


def get_auc(classes, predictions):
    # 与 fine-tuning.py 第 217 至 222 行相同，只把 data_generator.classes 换成参数
    onehot = OneHotEncoder()
    y = classes
    yonehot = onehot.fit_transform(np.array(y).reshape(-1, 1)).toarray()
    m = keras.metrics.AUC(name="auc")
    m.update_state(yonehot, predictions)
    return m.result().numpy()


def show(name, no, yes):
    y = np.array([0] * len(no) + [1] * len(yes))
    p = np.array(list(no) + list(yes), float)
    print(f"普通 {roc_auc_score(y, p):.4f}   公开代码 {get_auc(y, np.c_[1 - p, p]):.4f}   {name}")


print("keras", md.version("keras"), "scikit-learn", md.version("scikit-learn"))
show("4 张图：没病 0.1、0.2，有病 0.3、0.4", [0.1, 0.2], [0.3, 0.4])
show("52/31 张，对照：又对又有把握", [0.02] * 52, [0.98] * 31)
show("52/31 张，所有图打同一个分", [0.27] * 52, [0.27] * 31)
show("52/31 张，排序全对但都低于 0.5", [0.10] * 52, [0.40] * 31)
show("52/31 张，排序全反且都低于 0.5", [0.40] * 52, [0.10] * 31)
show("200/200 张，所有图打同一个分", [0.4] * 200, [0.4] * 200)
show("200/200 张，排序全对但都低于 0.5", [0.1] * 200, [0.4] * 200)
