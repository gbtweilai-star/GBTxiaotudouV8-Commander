# 视觉能力矩阵（19 op 全部可用）

## 已装模型
| 能力 | 模型 | 文件 | 大小 | 后端 |
|------|------|------|------|------|
| 目标检测 | YOLO11n | state/models/yolo11n.onnx | 10.4MB | yolo11n-onnx |
| 语义嵌入 | CLIP ViT-B/32 | state/models/clip_vision.onnx | 335MB | clip-vit-base-patch32-onnx |
| 姿态检测 | YOLO11n-pose | state/models/yolo11n-pose.onnx | 11.3MB | yolo11n-pose-onnx |
| 抠图分割 | SlimSAM-77 | state/models/slimsam_encoder.onnx + slimsam_decoder.onnx | 38MB | slimsam-77 |
| OCR | Windows OCR | 系统自带 | - | windows-media-ocr |
| UIA 控件树 | 系统 UIA | - | - | uia |
| 区域扫描 | OpenCV | 系统 | - | opencv.findContours |

## 35 个 op 一览（实测）
detect / objects（YOLO）、embed / vector / nearest / similarity（CLIP）、pose / keypoints / skeleton（姿态）、segment / cut / matte（SAM）、ocr / read / text / boxes（OCR）、ui / find / locate / elements / parse / outline / brief（UIA）、region / region_scan / regions / scan / template / template_match（OpenCV）、track / follow / track_frames / track_images（跟踪）、decide / arsenal / matrix / status（推理/矩阵）

## 调用约定
- `ve.see(query, op, region, ...)` 一步截屏→理解→回坐标
- `ve.run(op=...)` 单步调用
- detect/segment 等直接传本地图片路径
- CDP `Input.dispatchMouseEvent` 用视口坐标可穿透到 iframe
