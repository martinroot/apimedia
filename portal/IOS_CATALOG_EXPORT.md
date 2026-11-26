# iOS Catalog Export — preview contract

## Important: never ship a before/after preview as the catalog card image

The iOS catalog card must receive a **single generated preview**. A split/stitched before-after image is not a card preview.

Export mapping in `api.py`:

- `generated_image` → `split_preview` in the shipped `catalog.json` when `generated_image` exists;
- `split_preview` is only a fallback when there is no generated image;
- `source_image` is the optional input/reference image and must not be used as the card preview;
- `video_url` remains the video result URL.

Do not reverse the precedence to `split_preview` first. Files such as `*_split.jpg` are comparison media for admin/history, not public iOS card previews. If the iOS app shows a half-and-half card, inspect the exported `catalog.json` and confirm that `split_preview` points to the same single-image file as `generated_image`.

After changing catalog media or preview mapping:

1. remove/rebuild `showcase/ios_catalog_images.zip`;
2. rebuild `public/ios_catalog_v2_latest.zip`;
3. verify the target `catalog.json` entry and the referenced media file inside the ZIP;
4. clear the app's cached catalog before judging the result.
