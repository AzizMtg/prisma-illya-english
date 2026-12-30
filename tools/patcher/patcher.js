// Reads your own copy of the game, applies the differences and returns the patch folder as a zip.
// Nothing is sent anywhere: the page only reads the file you choose.
"use strict";

class PatchError extends Error {}

const CRC = new Uint32Array(256).map((_, n) => {
  for (let i = 0; i < 8; i++) n = n & 1 ? 0xEDB88320 ^ (n >>> 1) : n >>> 1;
  return n;
});
function crc32(bytes) {
  let c = 0xFFFFFFFF;
  for (let i = 0; i < bytes.length; i++) c = CRC[(c ^ bytes[i]) & 255] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}

async function inflate(bytes) {
  const s = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
  return new Uint8Array(await new Response(s).arrayBuffer());
}

async function read(file, at, size) {
  if (at < 0 || at + size > file.size) throw new PatchError("The file is incomplete: it ends too early. Please make a new copy of your game.");
  return new DataView(await file.slice(at, at + size).arrayBuffer());
}
const tag = (v, o, n) => String.fromCharCode(...new Uint8Array(v.buffer, v.byteOffset + o, n));
const u64 = (v, o) => v.getUint32(o, true) + v.getUint32(o + 4, true) * 2 ** 32;

const ENCRYPTED = "This copy is encrypted. The patcher needs a decrypted copy of your game: the kind that also runs in Azahar.";
const WRONG = "This doesn't look like a 3DS game. Choose the .3ds, .cci, .cxi or .cia file of the game.";

// Position of the main program (NCCH) in the file.
async function findProgram(file) {
  if (file.size < 0x4200) throw new PatchError(WRONG);
  const h = await read(file, 0, 0x200);
  if (tag(h, 0, 2) === "PK" || tag(h, 0, 2) === "7z" || tag(h, 0, 4) === "Rar!")
    throw new PatchError("This is a compressed archive. Unpack it first, then choose the game file inside.");
  if (tag(h, 0x100, 4) === "NCSD") return h.getUint32(0x120, true) * 0x200;
  if (tag(h, 0x100, 4) === "NCCH") return 0;
  if (h.getUint32(0, true) === 0x2020) {
    const up = n => Math.ceil(n / 64) * 64;
    const at = up(0x2020) + up(h.getUint32(8, true)) + up(h.getUint32(12, true)) + up(h.getUint32(16, true));
    if (tag(await read(file, at, 0x200), 0x100, 4) !== "NCCH") throw new PatchError(ENCRYPTED);
    return at;
  }
  throw new PatchError(WRONG);
}

// {path: [position, size]} of the game's files.
async function listFiles(file, ncch, patch) {
  const h = await read(file, ncch, 0x200);
  if (tag(h, 0x100, 4) !== "NCCH") throw new PatchError(ENCRYPTED);
  const title = u64(h, 0x118).toString(16).toUpperCase().padStart(16, "0");
  if (title !== patch.title) throw new PatchError("This is a different game (title ID " + title + "). The patch is for the Japanese version, " + patch.title + ".");
  const romfs = ncch + h.getUint32(0x1B0, true) * 0x200, exefs = ncch + h.getUint32(0x1A0, true) * 0x200;
  if (tag(await read(file, romfs, 0x60), 0, 4) !== "IVFC") throw new PatchError(ENCRYPTED);

  // The program's own checksum, as stored in the game, tells whether it is the version the patch was made for.
  const e = await read(file, exefs, 0x200);
  let code = "";
  for (let i = 0; i < 8; i++)
    if (tag(e, i * 16, 6) === ".code\0")
      code = [...new Uint8Array(e.buffer, 0x1E0 - i * 0x20, 0x20)].map(b => b.toString(16).padStart(2, "0")).join("");
  if (!code) throw new PatchError(ENCRYPTED);
  if (code !== patch.code) throw new PatchError("This copy of the game has a changed or different program, so the patch can't be used with it.");

  const l3 = romfs + 0x1000, r = await read(file, l3, 0x28), at = o => r.getUint32(o, true);
  const dirs = await read(file, l3 + at(12), at(16)), files = await read(file, l3 + at(28), at(32));
  const data = l3 + at(36), out = new Map(), text = new TextDecoder("utf-16le");
  const name = (v, o, n) => text.decode(new Uint8Array(v.buffer, o, n));
  const todo = [[0, ""]];
  while (todo.length) {
    let [d, path] = todo.pop();
    if (d) {
      const next = dirs.getUint32(d + 4, true);
      if (next !== 0xFFFFFFFF) todo.push([next, path]);
      path += name(dirs, d + 24, dirs.getUint32(d + 20, true)) + "/";
    }
    const child = dirs.getUint32(d + 8, true);
    if (child !== 0xFFFFFFFF) todo.push([child, path]);
    for (let f = dirs.getUint32(d + 12, true); f !== 0xFFFFFFFF; f = files.getUint32(f + 4, true))
      out.set(path + name(files, f + 32, files.getUint32(f + 28, true)), [data + u64(files, f + 8), u64(files, f + 16)]);
  }
  return out;
}

// Differences: repeated (new byte count, new bytes, copied byte count, position in the old file).
function applyDelta(old, ops, size) {
  const out = new Uint8Array(size);
  let p = 0, o = 0;
  const num = () => {
    let n = 0, m = 1, b;
    do { b = ops[p++]; n += (b & 127) * m; m *= 128; } while (b & 128);
    return n;
  };
  while (o < size) {
    const fresh = num();
    out.set(ops.subarray(p, p + fresh), o);
    p += fresh; o += fresh;
    const same = num(), from = num();
    out.set(old.subarray(from, from + same), o);
    o += same;
  }
  return out;
}

function makeZip(entries) {
  const parts = [], central = [], enc = new TextEncoder();
  let at = 0;
  for (const [path, bytes, crc] of entries) {
    const n = enc.encode(path), h = new DataView(new ArrayBuffer(30)), c = new DataView(new ArrayBuffer(46));
    h.setUint32(0, 0x04034B50, true); c.setUint32(0, 0x02014B50, true);
    c.setUint16(4, 20, true);
    for (const [v, o] of [[h, 4], [c, 6]]) {
      v.setUint16(o, 20, true); v.setUint16(o + 2, 0x800, true);
      v.setUint16(o + 8, 0x21, true);                   // 1 January 1980
      v.setUint32(o + 10, crc, true);
      v.setUint32(o + 14, bytes.length, true); v.setUint32(o + 18, bytes.length, true);
      v.setUint16(o + 22, n.length, true);
    }
    c.setUint32(42, at, true);
    parts.push(h, n, bytes); central.push(c, n);
    at += 30 + n.length + bytes.length;
  }
  const size = central.reduce((s, x) => s + x.byteLength, 0), e = new DataView(new ArrayBuffer(22));
  e.setUint32(0, 0x06054B50, true);
  e.setUint16(8, entries.length, true); e.setUint16(10, entries.length, true);
  e.setUint32(12, size, true); e.setUint32(16, at, true);
  return new Blob([...parts, ...central, e], { type: "application/zip" });
}

// patch: {title, code, files: [[path, old size, old crc, new size, new crc, ops size]], ips}, ops: all differences in a row
async function buildPatch(file, patch, ops, folder, progress = () => {}) {
  const found = await listFiles(file, await findProgram(file), patch), entries = [];
  let at = 0;
  for (const [i, [path, size, crc, newSize, newCrc, length]] of patch.files.entries()) {
    const where = found.get(path);
    if (!where || where[1] !== size) throw new PatchError("This copy of the game is different from the one the patch was made for (" + path + ").");
    const old = new Uint8Array((await read(file, ...where)).buffer);
    if (crc32(old) !== crc) throw new PatchError("This copy of the game is damaged or already changed (" + path + "). Please use an untouched copy.");
    const made = applyDelta(old, ops.subarray(at, at += length), newSize);
    if (crc32(made) !== newCrc) throw new PatchError("The patch came out wrong (" + path + "). Please report this.");
    entries.push([folder + "romfs/" + path, made, newCrc]);
    progress((i + 1) / patch.files.length);
  }
  const ips = Uint8Array.from(atob(patch.ips), c => c.charCodeAt(0));
  entries.push([folder + "code.ips", ips, crc32(ips)]);
  return makeZip(entries);
}

if (typeof module !== "undefined") module.exports = { buildPatch, inflate, PatchError };
