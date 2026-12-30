# Third-party models and assets

| What | Where | From | Licence |
|---|---|---|---|
| Facial expression model (FER+, quantised, last layer retrained by `tools/face` on FER2013 photos and [CREMA-D](https://github.com/CheyneyComputerScience/CREMA-D) videos, which are not included) | `frontend/public/models/face.onnx` | [Microsoft FERPlus](https://github.com/microsoft/FERPlus), via the ONNX Model Zoo | MIT |
| Second facial expression model (HSEmotion enet_b0_8_best_vgaf, last layer retrained the same way) | `frontend/public/models/face2.onnx`; `face.json` holds this app's own weights for small face movements | [HSEmotion](https://github.com/HSE-asavchenko/face-emotion-recognition), trained by its author on AffectNet | Apache 2.0 |
| Answer similarity model (all-MiniLM-L6-v2) | `backend/models/match` | [sentence-transformers](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache 2.0 |
| Contradiction model (nli-deberta-v3-xsmall) | `backend/models/check` | [cross-encoder](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall) | Apache 2.0 |
| Word emotion model | `backend/models/words` | Trained for this app (`tools/words`) on [GoEmotions](https://github.com/google-research/google-research/tree/master/goemotions) comments, which are not included | GoEmotions: Apache 2.0 |
| Face, eye, body and hand finders | Loaded from Google and jsDelivr when the interview page opens | [MediaPipe](https://github.com/google-ai-edge/mediapipe) | Apache 2.0 |
| Language model (Qwen2.5-1.5B-Instruct), optional | Fetched by `tools/get_voice_agent.py`, not included | [Qwen](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) | Apache 2.0 |
| Program that runs it (llama.cpp), optional | Fetched by `tools/get_voice_agent.py`, not included | [llama.cpp](https://github.com/ggml-org/llama.cpp) | MIT |
| Voice listener (first part of the Whisper tiny encoder, quantised and cut by `tools/voice`) | `frontend/public/models/voice.onnx` | [OpenAI Whisper](https://github.com/openai/whisper), via [onnx-community](https://huggingface.co/onnx-community/whisper-tiny) | MIT, Copyright (c) 2022 OpenAI |
| Voice tone and confidence layers | `frontend/public/models/voice.json` | Trained for this app (`tools/voice`) on [CREMA-D](https://github.com/CheyneyComputerScience/CREMA-D) recordings and on ordinary talk from the [AMI Meeting Corpus](https://groups.inf.ed.ac.uk/ami/corpus/), which also taught the part that hears "um". No recordings are included | CREMA-D: Open Database License. AMI: CC BY 4.0 |
| Eye weights (numbers only, no photos included) | `frontend/src/lib/gaze.js` | Fitted for this app (`tools/face/measure/eyes.py`) on [MPIIFaceGaze](https://arxiv.org/abs/1611.08860) | CC BY-NC-SA 4.0, so not for commercial use |
| Scales of the soft skills (numbers only, no clips included) | `backend/app/feedback.py` | Chosen for this app with viewers' ratings from [ChaLearn First Impressions V2](https://chalearnlap.cvc.uab.cat/dataset/24/description/) (`tools/ratings`) and timed transcripts of the AMI Meeting Corpus | CC BY-NC 4.0, so not for commercial use; CC BY 4.0 |
| Archivo typeface | `@fontsource-variable/archivo` | Omnibus-Type | SIL OFL 1.1 |

The eye weights and the scales are fine for free practice. If the app is ever sold, set them again with other data.

Used only to test, with nothing of them included: [RAVDESS](https://zenodo.org/records/1188976) (CC BY-NC-SA 4.0), [HaGRID](https://github.com/hukenovs/hagrid) (CC BY-SA 4.0), and three videos by WIKITONGUES on Wikimedia Commons (CC BY).

Apache 2.0 text: https://www.apache.org/licenses/LICENSE-2.0

## MIT licence (FER+ and OpenAI Whisper)

Copyright (c) Microsoft Corporation.
Copyright (c) 2022 OpenAI.

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
