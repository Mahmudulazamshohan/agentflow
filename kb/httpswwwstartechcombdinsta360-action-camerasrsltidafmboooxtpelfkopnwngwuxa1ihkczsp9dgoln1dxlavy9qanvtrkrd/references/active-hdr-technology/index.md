# Active HDR Technology

> Part of: Insta360 Action Camera Ecosystem & Imaging Architecture

## Description

A dynamic range expansion mode that balances highlights and shadows automatically. It utilizes AI to identify high-contrast zones (e.g., backlit scenes, sunset lighting) and applies real-time tone mapping to preserve detail in both the brightest and darkest parts of the frame.

## How It Works Internally

Active HDR works by analyzing a rolling buffer of frames to determine the dynamic range requirements. The AI identifies 'hot' spots (overexposed areas) and 'crushed' shadows. It then applies a non-linear tone mapping curve to the image data before it is encoded into the final file. This process happens in real-time, allowing the camera to adjust to changing lighting conditions—such as moving from a dark tunnel into bright sunlight—without blowing out the highlights or losing detail in the shadows.

## Use Cases

1. **Sunset Photography**: Keeps the sun from blowing out while keeping the foreground visible.
2. **Mountain Climbing**: Balances the bright snow and dark rock shadows.
3. **Underwater Exploration**: Helps manage the transition between deep water and surface light.

## Related Features

8K 360° Capture - Provides high-resolution data for HDR to process.
