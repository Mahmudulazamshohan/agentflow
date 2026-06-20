# FlowState Stabilization — Best Practices

> Part of: Insta360 Action Camera Ecosystem & Imaging Architecture

<best-practice id="flowstate-high-motion">**Enable for High Vibration**: Always enable FlowState when using hard mounts (e.g., bike handlebars) to filter out engine vibrations.

<gotcha id="rapid_rotation_warping">**Avoid 180-Degree Flips**: Extremely fast rotations can occasionally cause 'warping' if the algorithm's processing buffer is exceeded by the rotation speed.

<gotcha id="horizon_lock_limit">**Horizon Lock Limitations**: In very extreme tilts (over 45 degrees), Horizon Lock may struggle to maintain a perfect level, resulting in slight visual warping.\>
