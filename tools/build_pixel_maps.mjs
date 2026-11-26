/** Bake the project's pixel map art from its own existing surfaces and layouts. */
import { execFile } from "node:child_process";
import { readFile, mkdir, realpath } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs, promisify } from "node:util";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const assets = path.join(root, "game/asset");
const { values: options } = parseArgs({ options: {
  "battle-only": { type: "boolean" },
  "route-only": { type: "boolean" },
  "legacy-battle": { type: "boolean" },
  maps: { type: "string" },
  output: { type: "string" },
} });
const output = options.output ? path.resolve(options.output) : path.join(assets, "pixel");
const buildRoutes = !options["battle-only"] && options.maps === undefined;
if (options["route-only"] && (!buildRoutes || options["legacy-battle"])) {
  throw new Error("Use --route-only without battle options.");
}
if (options["legacy-battle"]) {
  const live = await realpath(path.join(assets, "pixel"));
  const legacyOutput = await realpath(output).catch(() => output);
  if (!options.output || legacyOutput === live) {
    throw new Error("Legacy battle art requires a separate --output directory.");
  }
}
const sharp = buildRoutes || options["legacy-battle"] ? require("sharp") : null;
const geometry = path.join(root, "metadata/map");
const W = 800;
const H = 600;
const STEP = 2;

function rgb(hex) {
  return [0, 2, 4].map(start => parseInt(hex.slice(start, start + 2), 16));
}

function ramp(stops) {
  return stops.map(([value, color]) => [value, rgb(color)]);
}

const tones = {
  slate: ramp([
    [0, "0a1019"], [17, "101923"], [25, "14212d"], [35, "192a39"],
    [47, "213343"], [59, "293b4d"], [71, "324658"], [83, "3b5061"],
    [96, "465c6b"], [111, "536975"], [125, "607782"], [139, "718690"],
    [153, "8598a0"], [170, "9dacb1"], [190, "b9c3c4"], [215, "d6d8ce"], [255, "fff1d3"],
  ]),
  stone: ramp([
    [0, "0b1017"], [20, "1a2025"], [36, "2a3131"], [52, "3a403c"],
    [68, "4a5149"], [85, "5d6153"], [101, "717366"], [118, "898777"],
    [135, "9d9884"], [151, "aaa58e"], [171, "c4b89c"], [196, "dfccb0"], [237, "fff0cf"],
  ]),
  ember: ramp([
    [0, "190f15"], [25, "3f2321"], [49, "713225"], [76, "a2452a"],
    [106, "c9572d"], [143, "e58135"], [184, "f5ab51"], [220, "ffda80"], [255, "fff3c5"],
  ]),
  brass: ramp([
    [0, "141418"], [25, "372921"], [51, "665038"], [77, "977044"],
    [110, "bc8a50"], [145, "d6a45f"], [178, "ebc076"], [207, "f7d795"], [255, "fff0cb"],
  ]),
  blue: ramp([
    [0, "091422"], [25, "142a44"], [49, "1b4573"], [73, "2368a0"],
    [101, "2e86c6"], [128, "449fe0"], [154, "62b9ef"], [186, "8bd4f6"], [236, "d9f6ff"],
  ]),
  cyan: ramp([
    [0, "0c171b"], [27, "163640"], [52, "245564"], [84, "317b86"],
    [119, "449da4"], [150, "61bdc1"], [184, "85d7d6"], [219, "b3ece5"], [255, "e9fff8"],
  ]),
  lilac: ramp([
    [0, "15121f"], [28, "332744"], [52, "53415f"], [78, "765886"],
    [111, "9472ac"], [143, "b38cc9"], [174, "cca8e6"], [207, "e2c4f0"], [255, "f9e4ff"],
  ]),
};

function nearestTone(light, choices) {
  for (let i = 1; i < choices.length; i++) {
    if (light < (choices[i - 1][0] + choices[i][0]) / 2) return choices[i - 1][1];
  }
  return choices.at(-1)[1];
}

function caveColor(r, g, b) {
  const light = r * 0.24 + g * 0.61 + b * 0.15;
  let palette = tones.slate;
  if (r - g > 21 && r - b > 34) palette = tones.ember;
  else if (r - b > 26 && g - b > 15) palette = tones.brass;
  else if (b - r > 29 && g - r > 22 && b - g < 30) palette = tones.cyan;
  else if (b - r > 37 && b - g > 28 && g > r + 4) palette = tones.blue;
  else if (b - g > 24 && r - g > 3) palette = tones.lilac;
  else if (r >= b - 5 && Math.max(r, b, g) - Math.min(r, b, g) < 22) palette = tones.stone;
  return nearestTone(light, palette);
}

function smoothstep(value, start, end) {
  const t = Math.max(0, Math.min(1, (value - start) / (end - start)));
  return t * t * (3 - 2 * t);
}

function interpolatedTone(light, choices) {
  for (let i = 1; i < choices.length; i++) {
    const [high, bright] = choices[i];
    if (light <= high) {
      const [low, dark] = choices[i - 1];
      const blend = (light - low) / (high - low);
      return dark.map((channel, index) => channel + (bright[index] - channel) * blend);
    }
  }
  return choices.at(-1)[1];
}

// Narrow light bands retain flat pixel clusters without the former high-contrast steps.
const battleTones = Object.fromEntries(Object.entries(tones).map(([name, choices]) => [
  name, Array.from({ length: 86 }, (_, index) => interpolatedTone(index * 3, choices)),
]));

function battleColor(r, g, b) {
  const light = Math.round((r * 0.24 + g * 0.61 + b * 0.15) / 3);
  const chroma = Math.max(r, g, b) - Math.min(r, g, b);
  const mixes = {
    stone: (1 - smoothstep(chroma, 14, 30)) * smoothstep(r - b, -11, 1),
    brass: smoothstep(r - b, 14, 36) * smoothstep(g - b, 5, 24),
    ember: smoothstep(r - g, 15, 32) * smoothstep(r - b, 24, 54),
    cyan: smoothstep(b - r, 23, 50) * smoothstep(g - r, 17, 45) * (1 - smoothstep(b - g, 23, 37)),
    blue: smoothstep(b - r, 26, 56) * smoothstep(b - g, 20, 45) * smoothstep(g - r, 0, 10),
    lilac: smoothstep(b - g, 19, 37) * smoothstep(r - g, -1, 10),
  };
  const color = battleTones.slate[light].slice();
  for (const [name, blend] of Object.entries(mixes)) {
    if (blend <= 0) continue;
    const material = battleTones[name][light];
    for (let channel = 0; channel < 3; channel++) {
      color[channel] += (material[channel] - color[channel]) * blend;
    }
  }
  return color.map(Math.round);
}

function surfaceSample(data, x, y) {
  const threshold = 39;
  const center = (y * W + x) * 3;
  const red = data[center], green = data[center + 1], blue = data[center + 2];
  let weight = 4 * threshold;
  let r = red * weight, g = green * weight, b = blue * weight;

  // Compare colors before averaging to keep hairline tile seams and marking icons sharp.
  for (let dy = Math.max(-1, -y); dy <= Math.min(1, H - 1 - y); dy++) {
    for (let dx = Math.max(-1, -x); dx <= Math.min(1, W - 1 - x); dx++) {
      if (!dx && !dy) continue;
      const index = center + (dy * W + dx) * 3;
      const dr = data[index] - red, dg = data[index + 1] - green, db = data[index + 2] - blue;
      const remaining = threshold - Math.abs(dr) - Math.abs(dg) - Math.abs(db);
      if (remaining <= 0) continue;
      const contribution = remaining * (dx && dy ? 1 : 2);
      weight += contribution;
      r += data[index] * contribution;
      g += data[index + 1] * contribution;
      b += data[index + 2] * contribution;
    }
  }
  return [r / weight, g / weight, b / weight];
}

async function readImage(file) {
  return sharp(file).removeAlpha().toColourspace("srgb").raw()
    .toBuffer({ resolveWithObject: true });
}

async function writeImage(file, data, width, height, palette = true) {
  await mkdir(path.dirname(file), { recursive: true });
  await sharp(data, { raw: { width, height, channels: 3 } })
    .png({ palette, colours: 128, dither: 0, compressionLevel: 9 }).toFile(file);
}

async function legacyBattleMap(entry) {
  const { data, info } = await readImage(path.join(root, "game", entry.file));
  if (info.width !== W || info.height !== H) throw new Error(`Unexpected map size: ${entry.file}`);
  const result = Buffer.alloc(data.length);
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      result.set(battleColor(...surfaceSample(data, x, y)), (y * W + x) * 3);
    }
  }
  await writeImage(path.join(output, path.relative("asset", entry.file)), result, W, H, false);
}

const chart = {
  outer: rgb("182632"), edge: rgb("3d5361"), border: rgb("101923"), inner: rgb("2a3b49"),
  panel: rgb("23343e"), line: rgb("111d29"), track: rgb("526c76"), text: rgb("e9dac1"),
};

const roomColors = [
  ["315c56", "74a48a", "24423d"],
  ["405565", "75909f", "2b4053"],
  ["6b5136", "bc945c", "4f3b2c"],
  ["73563d", "d3a869", "534031"],
  ["603e40", "b67e72", "442b35"],
].map(row => row.map(rgb));

function rectangle(canvas, x, y, width, height, color) {
  for (let py = y; py < y + height; py++) {
    for (let px = x; px < x + width; px++) canvas.set(color, (py * W + px) * 3);
  }
}

function chartText(canvas, original) {
  for (const [first, last] of [[24, 82], [566, 595]]) {
    for (let y = first; y < last; y++) {
      for (let x = 24; x < W - 24; x++) {
        const offset = (y * W + x) * 3;
        const [r, g, b] = original.subarray(offset, offset + 3);
        if (r > 54 || g > 66 || b > 81) {
          const vivid = Math.max(r, g, b);
          canvas.set(vivid > 175 && Math.max(r, g, b) - Math.min(r, g, b) < 65
            ? chart.text : caveColor(r, g, b), offset);
        }
      }
    }
  }
}

function roomIcon(canvas, icon, left, top, roomType, roomSize) {
  const [fill, bright, shade] = roomColors[roomType];
  rectangle(canvas, left, top, roomSize, roomSize, chart.border);
  rectangle(canvas, left + 2, top + 2, roomSize - 4, roomSize - 4, shade);
  rectangle(canvas, left + 4, top + 4, roomSize - 8, roomSize - 10, fill);
  rectangle(canvas, left + 4, top + 4, roomSize - 8, 2, bright);
  rectangle(canvas, left + 4, top + 6, 2, roomSize - 12, bright);
  for (let y = 8; y < roomSize - 8; y += STEP) {
    for (let x = 8; x < roomSize - 8; x += STEP) {
      const index = ((y + 1) * roomSize + x + 1) * 3;
      const [r, g, b] = icon.subarray(index, index + 3);
      if (Math.abs(r - 121) + Math.abs(g - 125) + Math.abs(b - 134) < 12) continue;
      rectangle(canvas, left + x, top + y, STEP, STEP, caveColor(r, g, b));
    }
  }
}

function connections(canvas, rooms, links, size) {
  for (const [first, second] of links) {
    const [, a, b] = rooms[first];
    const [, c, d] = rooms[second];
    const x = Math.min(a, c) + size / 2;
    const y = Math.min(b, d) + size / 2;
    if (b === d) {
      rectangle(canvas, x, y - 4, Math.abs(a - c), 8, chart.line);
      rectangle(canvas, x, y - 2, Math.abs(a - c), 4, chart.track);
    } else {
      rectangle(canvas, x - 4, y, 8, Math.abs(b - d), chart.line);
      rectangle(canvas, x - 2, y, 4, Math.abs(b - d), chart.track);
    }
  }
}

async function routeMaps() {
  const field = path.join(assets, "map/field");
  const routeFile = number => `cave-route-${number}.png`;
  const { room_size: roomSize, routes, links } = JSON.parse(
    await readFile(path.join(geometry, "cave-routes.json"), "utf8"),
  );
  const names = ["basic", "battle", "shop", "treasure", "boss"];
  const art = await Promise.all(names.map(
    async type => (await readImage(path.join(field, "icon", `${type}-room.png`))).data,
  ));
  const destination = path.join(output, "map/field");
  for (const [number, rooms] of routes.entries()) {
    const original = (await readImage(path.join(field, "main", routeFile(number)))).data;
    const background = Buffer.alloc(W * H * 3);
    rectangle(background, 0, 0, W, H, chart.outer);
    rectangle(background, 24, 98, 752, 438, chart.border);
    rectangle(background, 26, 100, 748, 434, chart.edge);
    rectangle(background, 30, 104, 740, 426, chart.inner);
    rectangle(background, 34, 108, 732, 418, chart.panel);
    rectangle(background, 24, 552, 752, 2, chart.edge);
    for (const x of [40, 740]) {
      for (const y of [114, 512]) {
        rectangle(background, x, y, 20, 2, chart.edge);
        rectangle(background, x + 8, y - 2, 4, 6, chart.edge);
      }
    }

    chartText(background, original);
    connections(background, rooms, links[number], roomSize);
    for (const [kind, left, top] of rooms) {
      if (kind !== 0) {
        roomIcon(background, art[kind], left, top, kind, roomSize);
        continue;
      }
      // Keep the existing localized start label exactly registered in its room.
      const start = Buffer.alloc(roomSize * roomSize * 3);
      for (let y = 0; y < roomSize; y++) {
        const offset = ((top + y) * W + left) * 3;
        original.copy(start, y * roomSize * 3, offset, offset + roomSize * 3);
      }
      roomIcon(background, start, left, top, kind, roomSize);
    }
    await writeImage(path.join(destination, "main", routeFile(number)), background, W, H);
  }
  const cover = Buffer.alloc(roomSize * roomSize * 3);
  for (let i = 0; i < cover.length; i += 3) cover.set(chart.panel, i);
  await writeImage(path.join(destination, "icon/empty.png"), cover, roomSize, roomSize);
  return routes.length;
}

if (!options["route-only"]) {
  // For a preview, pass --maps 0,15,77 --output .build/pixel-maps.
  const numbers = options.maps?.split(",").map(value => value.trim());
  if (numbers?.some(value => !/^\d+$/.test(value))) throw new Error("Expected comma-separated battle map numbers.");
  if (options["legacy-battle"]) {
    const manifest = JSON.parse(await readFile(path.join(geometry, "manifest.json"), "utf8"));
    const selected = numbers ? new Set(numbers.map(Number)) : null;
    const maps = selected ? manifest.maps.filter(map => selected.has(map.number)) : manifest.maps;
    if (!maps.length || (selected && maps.length !== selected.size)) throw new Error("Unknown battle map selection.");
    for (const map of maps) await legacyBattleMap(map);
    console.log(`Baked ${maps.length} legacy battle maps.`);
  } else {
    const command = [path.join(root, "tools/build_stylized_pixel_maps.py")];
    if (options.output) command.push("--output", path.join(output, "map/stage/main/cave"));
    else command.push("--apply");
    if (numbers) command.push("--maps", ...numbers);
    const { stdout } = await promisify(execFile)(process.env.PIXEL_MAP_PYTHON || "python", command);
    process.stdout.write(stdout);
  }
}
if (buildRoutes) {
  const routes = await routeMaps();
  console.log(`Baked ${routes} route maps and their matching fog tile.`);
}
