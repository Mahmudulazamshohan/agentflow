# Single-Lens Mode

> Part of: Insta360 Action Camera Ecosystem & Imaging Architecture

## Description

A software/firmware toggle that repurposes the 360° hardware into a traditional action camera with a wide field of view (170°). It is used for immediate content consumption and higher frame rates at lower resolutions without requiring post-production reframing.

## How It Works Internally

In Single-Lens Mode, the system ignores one of the two physical lenses and uses only the primary lens. The internal processing pipeline switches from a 'stitch' logic to a standard wide-angle projection. This reduces the computational load on the 5nm chip, allowing for higher frame rates (e.g., 120fps or 240fps) at lower resolutions. It also simplifies the metadata overhead since no spherical mapping is required.

## Use Cases

1. **Slow Motion Sports**: Capturing a jump or trick at 120fps using only one lens.
2. **Quick Social Sharing**: Recording content that doesn't need reframing for immediate upload to TikTok/Instagram.
3. **Extreme Wide-Angle Vlogging**: Using the 170° FOV to capture a wide scene without the complexity of 360 processing.

## Related Features

8K 360° Capture - The alternative mode providing full spherical coverage.
