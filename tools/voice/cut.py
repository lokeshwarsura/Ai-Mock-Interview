"""Whisper tiny's encoder, cut to 3 seconds of sound and its first three blocks.

python cut.py <tiny encoder_model_quantized.onnx> <out: frontend/public/models/voice.onnx>
The encoder is onnx-community/whisper-tiny on Hugging Face."""
import re,sys,onnx
from onnx import helper,numpy_helper,TensorProto
m=onnx.load(sys.argv[1]); g=m.graph; N=150
for i in g.initializer:
    if list(i.dims)[-2:-1]==[1500]: i.CopyFrom(numpy_helper.from_array(numpy_helper.to_array(i)[...,:N,:],i.name))
outs=[n.output[0] for n in g.node if re.fullmatch(r'/layers\.[12]/Add_1',n.name)]; assert len(outs)==2,outs
need,keep=set(outs),[]
for n in reversed(list(g.node)):
    if need&set(n.output): need|=set(n.input); keep.insert(0,n)
del g.node[:]; g.node.extend(keep)
del g.value_info[:]
for group in(g.initializer,):
    for i in [i for i in group if i.name not in need]: group.remove(i)
last=[helper.make_node('Concat',outs,['numbers'],axis=-1)]; g.node.extend(last); del g.output[:]; g.output.append(helper.make_tensor_value_info('numbers',TensorProto.FLOAT,None)); onnx.save(m,sys.argv[2])
import os; print(os.path.getsize(sys.argv[2])/1e6,'MB',sorted({n.op_type for n in g.node}))
