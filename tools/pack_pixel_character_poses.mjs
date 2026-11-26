import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sharp = require("sharp");
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const game = path.join(root, "game");
const meta = path.join(root, "metadata", "character");
const directories = ["front", "back"];
const resolution = 4;
const phases = 8;
const runtimeFrames = 16;
const readJson = async file => JSON.parse(await fs.readFile(path.join(meta, file), "utf8"));

function decodeFrame(data, width, rect) {
    const [left, top, w, h] = rect;
    const rgba = Buffer.alloc(w * h * 4);
    for (let y = 0; y < h; y++) {
        const line = ((top + y) * width + left) * 4;
        data.copy(rgba, y * w * 4, line, line + w * 4);
    }
    return { rgba, width: w, height: h };
}

function measure(frame) {
    const { rgba, width, height } = frame;
    const center = width / 2;
    const margin = width * 0.24;
    const counts = new Uint16Array(height);
    let top = height;
    for (let y = 0; y < height; y++) {
        for (let x = Math.floor(center - margin); x < center + margin; x++) {
            if (rgba[(y * width + x) * 4 + 3] >= 140) counts[y]++;
        }
        if (counts[y] >= 3) top = Math.min(top, y);
    }
    let floor = height - 1;
    while (floor > top && counts[floor] < Math.max(3, Math.floor(width * 0.033))) floor--;
    if (floor - top < height * 0.34) throw new Error("Missing or misaligned pose in the atlas");
    let left = width, right = 0;
    for (let y = Math.max(0, floor - Math.round(height * 0.045)); y <= floor; y++) {
        for (let x = Math.floor(center - margin); x < center + margin; x++) {
            if (rgba[(y * width + x) * 4 + 3] < 140) continue;
            left = Math.min(left, x);
            right = Math.max(right, x);
        }
    }
    return { x: (left + right) / 2, y: floor + 1, height: floor + 1 - top };
}

function pixelCell(source, anchor, scale, pivot, dimensions) {
    const [width, height] = dimensions;
    const targetX = pivot[0] / resolution, targetY = pivot[1] / resolution;
    const rgba = Buffer.alloc(width * height * 4);
    for (let y = 0; y < height; y++) {
        for (let x = 0; x < width; x++) {
            const srcX = Math.floor(anchor.x + (x + 0.5 - targetX) / scale);
            const srcY = Math.floor(anchor.y + (y + 0.5 - targetY) / scale);
            if (srcX < 0 || srcY < 0 || srcX >= source.width || srcY >= source.height) continue;
            const src = (srcY * source.width + srcX) * 4;
            if (source.rgba[src + 3] < 142) continue;
            const index = (y * width + x) * 4;
            rgba[index] = source.rgba[src];
            rgba[index + 1] = source.rgba[src + 1];
            rgba[index + 2] = source.rgba[src + 2];
            rgba[index + 3] = 255;
        }
    }
    return rgba;
}

async function readAtlas(filename) {
    const { data, info } = await sharp(filename).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
    return Array.from({ length: 16 }, (_, i) => {
        const column = i % 4, row = Math.floor(i / 4);
        const left = Math.round(column * info.width / 4), top = Math.round(row * info.height / 4);
        const right = Math.round((column + 1) * info.width / 4), bottom = Math.round((row + 1) * info.height / 4);
        return decodeFrame(data, info.width, [left, top, right - left, bottom - top]);
    });
}

async function originalHeight(motion) {
    const { data, info } = await sharp(path.join(game, motion.file)).ensureAlpha().raw()
        .toBuffer({ resolveWithObject: true });
    return measure(decodeFrame(data, info.width, motion.frames[0].rect)).height;
}

async function saveSheet(motion, frames, cellWidth, cellHeight) {
    if (motion.frames.length !== frames.length) throw new Error(`Unexpected frame count in ${motion.file}`);
    const artwork = [];
    for (const [i, rgba] of frames.entries()) {
        const [left, top, width, height] = motion.frames[i].rect;
        if (width !== cellWidth * resolution || height !== cellHeight * resolution) {
            throw new Error(`Frame dimensions have changed in ${motion.file}`);
        }
        const input = await sharp(rgba, { raw: { width: cellWidth, height: cellHeight, channels: 4 } })
            .resize(width, height, { kernel: "nearest" }).png().toBuffer();
        artwork.push({ input, left, top });
    }
    const out = path.join(game, "asset", "pixel", motion.file.slice("asset/".length));
    await fs.mkdir(path.dirname(out), { recursive: true });
    const { width, height } = await sharp(path.join(game, motion.file)).metadata();
    await sharp({ create: { width, height, channels: 4, background: "#00000000" } })
        .composite(artwork).png().toFile(out);
}

function attackTimeline(cells, hitFrame) {
    const starts = [
        0, Math.round(hitFrame * 0.22), Math.round(hitFrame * 0.45), Math.round(hitFrame * 0.73),
        hitFrame, hitFrame + 2, Math.round((hitFrame + 2 + 15) / 2), 15,
    ];
    return Array.from({ length: runtimeFrames }, (_, frame) => cells[starts.findLastIndex(start => start <= frame)]);
}

const [profile, file, frame] = process.argv.slice(2);
const hitFrame = Number(frame);
if (!profile || !file || ![7, 8, 10].includes(hitFrame)) {
    throw new Error("Usage: node tools/pack_pixel_character_poses.mjs <profile> <4x4-atlas.png> <hit-frame>");
}
const attack = await readJson(`sprites/${profile}.json`);
const idle = await readJson(`idle/${attack.idle_animation_id || profile}.json`);
const views = await readAtlas(file);
const anchors = views.map(measure);
const totalOriginalHeight = await Promise.all(directories.map(direction => originalHeight(idle.animations[direction])));
const totalReadyHeight = anchors[0].height + anchors[phases].height;
const scale = (totalOriginalHeight[0] + totalOriginalHeight[1]) / totalReadyHeight / resolution;
const dimensions = idle.cell_size.map(n => n / resolution);

for (const [view, direction] of directories.entries()) {
    const offset = view * phases;
    const cells = views.slice(offset, offset + phases)
        .map((pose, i) => pixelCell(pose, anchors[offset + i], scale, idle.pivot, dimensions));
    const idleFrames = Array.from({ length: runtimeFrames }, (_, i) => i < 5 || i >= 12 ? cells[0] : cells[7]);
    await saveSheet(idle.animations[direction], idleFrames, ...dimensions);
    cells[7] = cells[0];
    await saveSheet(attack.directional_attack_sheets[direction], attackTimeline(cells, hitFrame), ...dimensions);
}
const rawAtlas = path.join(game, "asset", "pixel", "character", "player", "icon", "source", profile, "pose-atlas.png");
if (path.resolve(file) !== rawAtlas) {
    await fs.mkdir(path.dirname(rawAtlas), { recursive: true });
    await fs.copyFile(file, rawAtlas);
}
console.log(`Registered ${profile}: ${phases} drawn poses in each direction with the impact at frame ${hitFrame}.`);
