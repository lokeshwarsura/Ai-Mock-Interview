"""Turns FER2013 photos into the numbers retrain.py needs, for both face models.

python features.py <full FER+ onnx> <enet_b0_8_best_vgaf.onnx> <folder with *.tar> <train or test> <folder out>
The .tar files are the WebDataset shards of FER2013 (clip-benchmark/wds_fer2013 on Hugging Face), train or test.
Writes <folder out>/plus/<kind>.npz and <folder out>/hse/<kind>.npz.
"""
import glob, io, os, sys, tarfile
import numpy as np, onnx, onnxruntime as ort
from onnx import TensorProto, helper
from PIL import Image

# The data set's own order is angry, disgusted, afraid, happy, neutral, sad, surprised. retrain.py uses the order of the app.
ORDER = (4, 5, 6, 1, 0, 3, 2)
MEAN, SCALE = np.array([.485, .456, .406], np.float32), np.array([.229, .224, .225], np.float32)

def reader(path, layer=None):
    model = onnx.load(path); layer = layer or [n for n in model.graph.node if n.op_type in ("Gemm", "MatMul")][-1].input[0]
    model.graph.output.append(helper.make_tensor_value_info(layer, TensorProto.FLOAT, None))
    session = ort.InferenceSession(model.SerializeToString()); name = session.get_inputs()[0].name
    return lambda x: session.run([layer], {name: x})[0].ravel().astype(np.float16)

plus, hse = reader(sys.argv[1], "Dropout680_Output_0"), reader(sys.argv[2])
photos = {}
for path in sorted(glob.glob(f"{sys.argv[3]}/*.tar")):
    with tarfile.open(path) as tar:
        for item in tar:
            key, kind = item.name.rsplit(".", 1); photos.setdefault(path + key, {})[kind] = tar.extractfile(item).read()
P, H, Y = [], [], []
for _, p in sorted(photos.items()):
    photo = Image.open(io.BytesIO(p["jpg"]))
    P.append(plus(np.asarray(photo.convert("L").resize((64, 64), Image.BILINEAR), np.float32)[None, None]))
    colour = np.asarray(photo.convert("RGB").resize((224, 224), Image.BILINEAR), np.float32) / 255
    H.append(hse(((colour - MEAN) / SCALE).transpose(2, 0, 1)[None])); Y.append(ORDER[int(p["cls"])])
for name, F in (("plus", P), ("hse", H)):
    os.makedirs(f"{sys.argv[5]}/{name}", exist_ok=True); np.savez(f"{sys.argv[5]}/{name}/{sys.argv[4]}.npz", F=np.array(F), Y=np.array(Y))
print(len(Y), "photos")
