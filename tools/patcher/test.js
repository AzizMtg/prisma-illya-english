// node test.js <your game.3ds> <patcher page.html> <build folder>: the page must give exactly the build folder.
"use strict";
const fs = require("fs"), path = require("path"), { buildPatch, inflate } = require("./patcher.js");
const [game, page, build] = process.argv.slice(2);
const html = fs.readFileSync(page, "utf8"), part = id => html.match(new RegExp(`id="${id}">([^<]*)<`))[1];

// The game with some bytes changed, without copying it.
const changed = (blob, edits, from = 0, size = blob.size - from) => ({
  size,
  slice: (a, b) => ({
    arrayBuffer: async () => {
      const out = Buffer.from(await blob.slice(from + a, from + Math.min(b, size)).arrayBuffer());
      for (const [at, bytes] of edits)
        for (let i = 0; i < bytes.length; i++) if (at + i >= a && at + i < b) out[at + i - a] = bytes[i];
      return new Uint8Array(out).buffer;
    },
  }),
});
// A stored zip, read back independently of the code that wrote it.
function unzip(b) {
  const out = new Map(), end = b.length - 22;
  let p = b.readUInt32LE(end + 16);
  for (let i = b.readUInt16LE(end + 10); i--;) {
    const size = b.readUInt32LE(p + 24), n = b.readUInt16LE(p + 28), at = b.readUInt32LE(p + 42);
    const data = at + 30 + b.readUInt16LE(at + 26);
    out.set(b.toString("utf8", p + 46, p + 46 + n), b.subarray(data, data + size));
    p += 46 + n;
  }
  return out;
}

(async () => {
  let bad = 0;
  const check = (name, ok, note = "") => { bad += !ok; console.log(ok ? "ok  " : "FAIL", name, note); };
  const patch = JSON.parse(part("patch")), ops = await inflate(Buffer.from(part("ops"), "base64"));
  const rom = await fs.openAsBlob(game), N = 0x4000;
  const want = new Map(fs.readdirSync(build, { recursive: true }).filter(f => fs.statSync(path.join(build, f)).isFile())
    .map(f => [f.replaceAll("\\", "/"), fs.readFileSync(path.join(build, f))]));
  async function good(name, file, folder) {
    const got = unzip(Buffer.from(await (await buildPatch(file, patch, ops, folder)).arrayBuffer()));
    const wrong = [...want].filter(([f, b]) => !got.get(folder + f)?.equals(b)).map(x => x[0]);
    check(name, got.size === want.size && !wrong.length, `${got.size} files` + (wrong.length ? ", wrong: " + wrong.slice(0, 3) : ""));
  }
  async function fails(name, file, words) {
    try { await buildPatch(file, patch, ops, ""); check(name, false, "no error"); }
    catch (e) { check(name, e.constructor.name === "PatchError" && e.message.includes(words), "-> " + e.message); }
  }
  await good("3ds file, 3DS folder", rom, "luma/titles/" + patch.title + "/");
  const cxi = changed(rom, [], N);
  await good("cxi file", cxi, "");
  // A cia is a header, three blocks and then the same program.
  const head = Buffer.alloc(0x2020 + 0x20 + 0xA00 + 0x380 + 0x200);
  head.writeUInt32LE(0x2020, 0); [0xA00, 0x350, 0x1F4].forEach((n, i) => head.writeUInt32LE(n, 8 + 4 * i));
  const start = 0x2040 + 0xA00 + 0x380 + 0x200;
  await good("cia file", changed(new Blob([head.subarray(0, start), rom.slice(N, N + 0xE9A00 * 0x200)]), []), "");
  const h = Buffer.from(await rom.slice(N, N + 0x200).arrayBuffer());
  const romfs = N + h.readUInt32LE(0x1B0) * 0x200, exefs = N + h.readUInt32LE(0x1A0) * 0x200;
  await fails("encrypted", changed(rom, [[romfs, [1, 2, 3, 4]]]), "encrypted");
  await fails("other game", changed(rom, [[N + 0x118, [0, 1]]]), "different game");
  await fails("other program version", changed(rom, [[exefs + 0x1E0, [0, 0, 0]]]), "different program");
  await fails("cut off", changed(rom, [], 0, romfs + 0x2000), "ends too early");
  await fails("zip archive", new Blob([Buffer.concat([Buffer.from("PK\x03\x04"), Buffer.alloc(0x5000)])]), "compressed archive");
  await fails("some other file", new Blob([Buffer.alloc(0x5000)]), "3DS game");
  await fails("tiny file", new Blob(["hello"]), "3DS game");
  const l3 = romfs + 0x1000, data = l3 + Buffer.from(await rom.slice(l3, l3 + 0x28).arrayBuffer()).readUInt32LE(36);
  // Damage a byte inside a file the patch needs.
  const first = Buffer.from(fs.readFileSync(path.join(path.dirname(build), "extracted", "romfs", patch.files[0][0])));
  const area = Buffer.from(await rom.slice(data, data + 2 ** 28).arrayBuffer()), spot = area.indexOf(first);
  await fails("damaged file", changed(rom, [[data + spot + 100, [area[spot + 100] ^ 255]]]), "damaged");
  console.log(bad ? bad + " FAILED" : "all passed");
  process.exit(bad ? 1 : 0);
})();
