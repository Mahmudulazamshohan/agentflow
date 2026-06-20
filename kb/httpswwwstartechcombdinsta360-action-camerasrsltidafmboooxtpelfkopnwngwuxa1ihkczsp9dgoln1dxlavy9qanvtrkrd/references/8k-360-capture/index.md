# 8K 360° Capture

> Part of: Insta360 Action Camera Ecosystem & Imaging Architecture

## Description

The flagship capability of the Insta360 X4 series, providing high-resolution spherical video. It utilizes a dual-lens system and a 5nm AI chip to capture 8K resolution at 30fps or 5.7K at 60fps. This feature is designed for 'shoot first, frame later' workflows, allowing creators to capture the entire environment and select the specific narrative angle during post-production.

## How It Works Internally

The system captures two separate high-resolution images simultaneously from dual lenses. These are fed into a real-time stitching engine powered by a 5nm AI chip. The algorithm identifies common points in the overlapping field of view to merge the images into a single equirectangular projection. At 8K resolution, the pipeline must handle massive bitrates; the system uses a high-speed internal bus to move data from the image sensors to the processing unit where stitching and metadata embedding (GPS, orientation) occur before writing to the microSD card.

## Use Cases

1. **Extreme Sports (Downhill MTB)**: Use 8K at 30fps to capture the vast landscape while maintaining high detail for later reframing. 
2. **Travel Vlogs**: Capture a full 360-degree sphere of a city street; use 'Keyframe' points to jump between landmarks in post-production.
3. **Action Sports (Skiing)**: Use 8K with Horizon Lock to ensure the horizon remains level even as the skier leans into turns.

## Related Features

FlowState Stabilization - Provides the underlying stability for 8K frames; Single-Lens Mode - Allows switching from 360 to standard wide-angle.
