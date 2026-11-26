/** Register the redrawn poses to the existing gameplay anchor and timing. */
import { mkdir, readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const sharp = require("sharp");
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const game = path.join(root, "game");
const assetRoot = path.join(game, "asset");
const pixelRoot = path.join(assetRoot, "pixel");
const step = 4;

// Horizontal body anchors register the drawn motion root and planted stance.
// The lunge still advances the torso within its original 320px game slot.
const sourceAnchors = {
  "goblin-scout": [227, 227, 230, 227, 228, 216, 201, 226],
  "armored-skeleton": [211, 209, 214, 211, 210, 219, 199, 216],
  "ancient-guardian": [222, 222, 223, 222, 222, 229, 196, 219],
};

async function rgba(file) {
  const result = await sharp(file).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  return { pixels: result.data, width: result.info.width, height: result.info.height };
}

function alphaBounds(image, left, top, width, height) {
  let x1 = width, y1 = height, x2 = 0, y2 = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (image.pixels[((y + top) * image.width + left + x) * 4 + 3] >= 145) {
        x1 = Math.min(x1, x);
        y1 = Math.min(y1, y);
        x2 = Math.max(x2, x + 1);
        y2 = Math.max(y2, y + 1);
      }
    }
  }
  if (x1 >= x2 || y1 >= y2) throw new Error("The pose cell has no visible pixels");
  return { left: x1, top: y1, right: x2, bottom: y2, height: y2 - y1 };
}

function register(image, pose, width, height, pivot, scale, anchor, stanceShift) {
  const cellWidth = Math.floor(image.width / 4);
  const cellHeight = Math.floor(image.height / 2);
  const left = (pose % 4) * cellWidth;
  const top = Math.floor(pose / 4) * cellHeight;
  const bounds = alphaBounds(image, left, top, cellWidth, cellHeight);
  const target = Buffer.alloc(width * height * 4);
  const xOffset = pivot[0] % step;
  const yOffset = pivot[1] % step;

  for (let y = yOffset; y + step <= height; y += step) {
    for (let x = xOffset; x + step <= width; x += step) {
      let red = 0, green = 0, blue = 0, opaque = 0;
      // Supersample the untouched pose, then write a sharp game-grid pixel.
      for (let sy = 0.5; sy < step; sy += 1) {
        const sourceY = Math.floor((y + sy - pivot[1]) / scale + bounds.bottom);
        if (sourceY < 0 || sourceY >= cellHeight) continue;
        for (let sx = 0.5; sx < step; sx += 1) {
          const sourceX = Math.floor((x + sx - pivot[0] - stanceShift) / scale + anchor);
          if (sourceX < 0 || sourceX >= cellWidth) continue;
          const index = ((top + sourceY) * image.width + left + sourceX) * 4;
          const alpha = image.pixels[index + 3];
          red += image.pixels[index] * alpha;
          green += image.pixels[index + 1] * alpha;
          blue += image.pixels[index + 2] * alpha;
          opaque += alpha;
        }
      }
      if (opaque < 0.44 * 255 * step * step) continue;
      const color = [Math.round(red / opaque), Math.round(green / opaque), Math.round(blue / opaque), 255];
      for (let dy = 0; dy < step; dy++) {
        for (let dx = 0; dx < step; dx++) target.set(color, ((y + dy) * width + x + dx) * 4);
      }
    }
  }
  return target;
}

function attackPose(frame, impact, frames) {
  if (frame < 3 || frame === frames - 1) return 4;
  if (frame < impact) return 5;
  if (frame <= impact + 1) return 6;
  return 7;
}

async function saveSheet(cells, selectPose, width, height, columns, count, destination) {
  const sheetWidth = width * columns;
  const sheetHeight = height * Math.ceil(count / columns);
  const sheet = Buffer.alloc(sheetWidth * sheetHeight * 4);
  for (let frame = 0; frame < count; frame++) {
    const left = (frame % columns) * width;
    const top = Math.floor(frame / columns) * height;
    const cell = cells[selectPose(frame)];
    for (let y = 0; y < height; y++) {
      cell.copy(sheet, ((top + y) * sheetWidth + left) * 4, y * width * 4, (y + 1) * width * 4);
    }
  }
  await mkdir(path.dirname(destination), { recursive: true });
  await sharp(sheet, { raw: { width: sheetWidth, height: sheetHeight, channels: 4 } })
    .png({ palette: true, colours: 128, dither: 0, compressionLevel: 9 }).toFile(destination);
}

const meta = JSON.parse(await readFile(path.join(root, "metadata/character/monster-motion.json"), "utf8"));
const [width, height] = meta.frame_size;
for (const [name, spec] of Object.entries(meta.monsters)) {
  if (spec.connected_pose_atlas) continue;
  const source = path.join(pixelRoot, "character/monster/icon/source", spec.folder, "pose-atlas.png");
  const art = await rgba(source);
  const baseAttack = await rgba(path.join(game, spec.attack_sheet));
  const originalSize = alphaBounds(baseAttack, 0, 0, width, height).height;
  const cellWidth = Math.floor(art.width / 4);
  const cellHeight = Math.floor(art.height / 2);
  const drawnSize = alphaBounds(art, 0, cellHeight, cellWidth, cellHeight).height;
  const scale = originalSize / drawnSize;
  const cells = sourceAnchors[name].map((anchor, index) => register(
    art, index, width, height, meta.pivot, scale, anchor, index === 6 ? 4 : 0,
  ));

  const variant = file => path.join(pixelRoot, path.relative(assetRoot, path.join(game, file)));
  await saveSheet(cells, frame => Math.floor(frame * 4 / meta.frame_count), width, height,
    meta.columns, meta.frame_count, variant(spec.walk_sheet));
  await saveSheet(cells, frame => attackPose(frame, spec.impact_frame, meta.frame_count), width, height,
    meta.columns, meta.frame_count, variant(spec.attack_sheet));
  console.log(`Registered ${name} walk and attack at ${meta.pivot.join(", ")}; hit frame ${spec.impact_frame}.`);
}
