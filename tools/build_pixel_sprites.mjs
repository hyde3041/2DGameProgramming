import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sharp = require("sharp");
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const characterMetadata = path.join(root, "metadata", "character");
const game = path.join(root, "game");
const pixelAssetRoot = path.join(game, "asset", "pixel");
const blockSize = 4;
const paletteSize = 44;
const readJson = async file => JSON.parse(await fs.readFile(path.join(characterMetadata, file), "utf8"));

function colorKey(r, g, b) {
    return ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3);
}

function addColor(histogram, r, g, b) {
    const key = colorKey(r, g, b);
    const entry = histogram.get(key) || { rgb: [0, 0, 0], count: 0 };
    entry.rgb[0] += r;
    entry.rgb[1] += g;
    entry.rgb[2] += b;
    entry.count++;
    histogram.set(key, entry);
}

async function sampleSheet(file, histogram) {
    const { data, info } = await sharp(path.join(game, file)).ensureAlpha().raw()
        .toBuffer({ resolveWithObject: true });
    const { width, height } = info;
    if (width % blockSize || height % blockSize) {
        throw new Error(`Sprite sheet does not align to the pixel grid: ${file}`);
    }
    const columns = width / blockSize;
    const rows = height / blockSize;
    const pixels = Buffer.alloc(columns * rows * 4);
    for (let y = 0; y < rows; y++) {
        for (let x = 0; x < columns; x++) {
            let red = 0, green = 0, blue = 0, total = 0, high = 0;
            for (let dy = 0; dy < blockSize; dy++) {
                for (let dx = 0; dx < blockSize; dx++) {
                    const i = ((y * blockSize + dy) * width + x * blockSize + dx) * 4;
                    const alpha = data[i + 3];
                    red += data[i] * alpha;
                    green += data[i + 1] * alpha;
                    blue += data[i + 2] * alpha;
                    total += alpha;
                    high = Math.max(high, alpha);
                }
            }
            const average = total / (blockSize ** 2);
            if (average < 46 || high >= 224 && average < 100) continue;
            const r = Math.round(red / total), g = Math.round(green / total), b = Math.round(blue / total);
            const i = (y * columns + x) * 4;
            pixels[i] = r;
            pixels[i + 1] = g;
            pixels[i + 2] = b;
            pixels[i + 3] = high >= 224 ? 255 : Math.min(192, Math.round(average / 64) * 64);
            addColor(histogram, r, g, b);
        }
    }
    return { file, pixels, columns, rows };
}

function box(entries) {
    const low = [255, 255, 255], high = [0, 0, 0];
    let count = 0;
    for (const { rgb, count: weight } of entries) {
        count += weight;
        for (let i = 0; i < 3; i++) {
            low[i] = Math.min(low[i], rgb[i]);
            high[i] = Math.max(high[i], rgb[i]);
        }
    }
    const spread = high.map((value, axis) => value - low[axis]);
    const axis = spread.indexOf(Math.max(...spread));
    return { entries, count, axis, score: spread[axis] * Math.sqrt(count) };
}

function sharedPalette(histogram) {
    const entries = [...histogram.values()].map(({ rgb, count }) => ({
        rgb: rgb.map(value => value / count),
        count,
    }));
    const boxes = [box(entries)];
    while (boxes.length < paletteSize) {
        boxes.sort((a, b) => b.score - a.score);
        const split = boxes.findIndex(item => item.entries.length > 1);
        if (split < 0) break;
        const [item] = boxes.splice(split, 1);
        item.entries.sort((a, b) => a.rgb[item.axis] - b.rgb[item.axis]);
        let count = 0;
        let middle = 0;
        while (middle < item.entries.length - 1 && count < item.count / 2) {
            count += item.entries[middle++].count;
        }
        boxes.push(box(item.entries.slice(0, middle)), box(item.entries.slice(middle)));
    }
    return boxes.map(item => {
        const sums = [0, 0, 0];
        for (const { rgb, count } of item.entries) {
            for (let i = 0; i < 3; i++) sums[i] += rgb[i] * count;
        }
        return sums.map(value => Math.round(value / item.count));
    });
}

function matchColor(palette, r, g, b) {
    let closest = palette[0], distance = Infinity;
    for (const candidate of palette) {
        const error = 2 * (r - candidate[0]) ** 2 + 3 * (g - candidate[1]) ** 2 + (b - candidate[2]) ** 2;
        if (error < distance) {
            closest = candidate;
            distance = error;
        }
    }
    return closest;
}

async function buildSideIdle(file, paletteSources) {
    const histogram = new Map();
    const side = await sampleSheet(file, histogram);
    for (const source of new Set(paletteSources)) {
        if (source !== file) await sampleSheet(source, histogram);
    }
    const palette = sharedPalette(histogram);
    if (!palette.length) throw new Error(`No visible sprite pixels in ${file}`);
    const cache = new Map();
    const { pixels, columns, rows } = side;
    if (!file.startsWith("asset/")) throw new Error(`Invalid asset path: ${file}`);
    for (let i = 0; i < pixels.length; i += 4) {
        if (!pixels[i + 3]) continue;
        const r = pixels[i], g = pixels[i + 1], b = pixels[i + 2];
        const key = (r << 16) | (g << 8) | b;
        if (!cache.has(key)) cache.set(key, matchColor(palette, r, g, b));
        pixels.set(cache.get(key), i);
    }
    const output = path.join(pixelAssetRoot, file.slice("asset/".length));
    await fs.mkdir(path.dirname(output), { recursive: true });
    await sharp(pixels, { raw: { width: columns, height: rows, channels: 4 } })
        .resize(columns * blockSize, rows * blockSize, { kernel: "nearest" })
        .png().toFile(output);
}

let count = 0;
const spriteFiles = await fs.readdir(path.join(characterMetadata, "sprites"));
for (const name of spriteFiles.filter(name => name.endsWith(".json") && name !== "manifest.json").sort()) {
    const attack = await readJson(`sprites/${name}`);
    if (attack.native_pixel_art) continue;
    const idle = await readJson(`idle/${attack.idle_animation_id || attack.id}.json`);
    const side = idle.animations.right || idle.animations[attack.direction_aliases?.right];
    if (!side) continue;
    const sources = [
        ...Object.values(idle.animations).map(motion => motion.file),
        ...["front", "back"].map(view => attack.directional_attack_sheets[view].file),
    ];
    await buildSideIdle(side.file, sources);
    count++;
}
console.log(`Built ${count} side-view pixel-art idle sheets.`);
