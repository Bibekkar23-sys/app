/* =========================================================
   Graminova AI / SkillSetu - Offline ISO/IEC 18004 QR Encoder
   Byte mode, Error Correction Level L, Versions 1-10
   Zero external dependencies (CSP-compliant)
   ========================================================= */
(function () {
  "use strict";

  // Galois Field GF(256) with primitive polynomial 0x11D
  const EXP = new Array(512);
  const LOG = new Array(256);
  (function initGF() {
    let x = 1;
    for (let i = 0; i < 255; i++) {
      EXP[i] = x;
      LOG[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];
  })();

  function gfMul(a, b) {
    if (a === 0 || b === 0) return 0;
    return EXP[LOG[a] + LOG[b]];
  }

  function rsGenerator(degree) {
    let poly = [1];
    for (let i = 0; i < degree; i++) {
      const next = new Array(poly.length + 1).fill(0);
      const factor = EXP[i];
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], factor);
      }
      poly = next;
    }
    return poly;
  }

  function rsEncode(data, ecCount) {
    const gen = rsGenerator(ecCount);
    const res = new Array(ecCount).fill(0);
    for (let i = 0; i < data.length; i++) {
      const factor = data[i] ^ res[0];
      res.shift();
      res.push(0);
      if (factor !== 0) {
        for (let j = 0; j < ecCount; j++) {
          res[j] ^= gfMul(gen[j + 1], factor);
        }
      }
    }
    return res;
  }

  // Version tables (Level L): [eccPerBlock, [[blockCount, dataCodewords], ...]]
  const VERSION_SPECS = [
    null,
    [7, [[1, 19]]],                  // V1
    [10, [[1, 34]]],                 // V2
    [15, [[1, 55]]],                 // V3
    [20, [[1, 80]]],                 // V4
    [26, [[1, 108]]],                // V5
    [18, [[2, 68]]],                 // V6
    [20, [[2, 78]]],                 // V7
    [24, [[2, 97]]],                 // V8
    [30, [[2, 116]]],                // V9
    [18, [[2, 68], [2, 69]]]         // V10
  ];

  const ALIGNMENT_POS = [
    null,
    [],
    [6, 18],
    [6, 22],
    [6, 26],
    [6, 30],
    [6, 34],
    [6, 22, 38],
    [6, 24, 42],
    [6, 26, 46],
    [6, 28, 50]
  ];

  function utf8Bytes(str) {
    if (typeof TextEncoder !== "undefined") {
      return Array.from(new TextEncoder().encode(String(str)));
    }
    const out = [];
    const s = unescape(encodeURIComponent(String(str)));
    for (let i = 0; i < s.length; i++) out.push(s.charCodeAt(i));
    return out;
  }

  function pickVersion(byteLen) {
    for (let v = 1; v < VERSION_SPECS.length; v++) {
      const blocks = VERSION_SPECS[v][1];
      let dataBytes = 0;
      for (let i = 0; i < blocks.length; i++) dataBytes += blocks[i][0] * blocks[i][1];
      const countBits = v < 10 ? 8 : 16;
      const maxBytes = Math.floor((dataBytes * 8 - 4 - countBits) / 8);
      if (byteLen <= maxBytes) return v;
    }
    return -1;
  }

  function buildDataCodewords(bytes, version) {
    const blocks = VERSION_SPECS[version][1];
    let totalData = 0;
    for (let i = 0; i < blocks.length; i++) totalData += blocks[i][0] * blocks[i][1];

    const bits = [];
    function pushBits(val, len) {
      for (let i = len - 1; i >= 0; i--) bits.push((val >>> i) & 1);
    }

    pushBits(0b0100, 4); // Byte mode
    pushBits(bytes.length, version < 10 ? 8 : 16);
    for (let i = 0; i < bytes.length; i++) pushBits(bytes[i], 8);

    // Terminator
    const capBits = totalData * 8;
    const term = Math.min(4, capBits - bits.length);
    for (let i = 0; i < term; i++) bits.push(0);
    while (bits.length % 8 !== 0) bits.push(0);

    const codewords = [];
    for (let i = 0; i < bits.length; i += 8) {
      let b = 0;
      for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
      codewords.push(b);
    }

    const pads = [0xec, 0x11];
    let p = 0;
    while (codewords.length < totalData) {
      codewords.push(pads[p & 1]);
      p++;
    }
    return codewords;
  }

  function interleave(dataCodewords, version) {
    const [eccPerBlock, blockGroups] = VERSION_SPECS[version];
    const dataBlocks = [];
    const ecBlocks = [];
    let offset = 0;

    for (let g = 0; g < blockGroups.length; g++) {
      const [count, len] = blockGroups[g];
      for (let i = 0; i < count; i++) {
        const block = dataCodewords.slice(offset, offset + len);
        offset += len;
        dataBlocks.push(block);
        ecBlocks.push(rsEncode(block, eccPerBlock));
      }
    }

    const out = [];
    const maxDataLen = Math.max.apply(null, dataBlocks.map((b) => b.length));
    for (let i = 0; i < maxDataLen; i++) {
      for (let b = 0; b < dataBlocks.length; b++) {
        if (i < dataBlocks[b].length) out.push(dataBlocks[b][i]);
      }
    }
    for (let i = 0; i < eccPerBlock; i++) {
      for (let b = 0; b < ecBlocks.length; b++) {
        out.push(ecBlocks[b][i]);
      }
    }
    return out;
  }

  function createMatrix(version) {
    const size = version * 4 + 17;
    const mod = Array.from({ length: size }, () => new Array(size).fill(false));
    const isFunc = Array.from({ length: size }, () => new Array(size).fill(false));

    function setFunc(r, c, val) {
      if (r >= 0 && r < size && c >= 0 && c < size) {
        mod[r][c] = Boolean(val);
        isFunc[r][c] = true;
      }
    }

    function drawFinder(r0, c0) {
      for (let r = -1; r <= 7; r++) {
        for (let c = -1; c <= 7; c++) {
          const on =
            r >= 0 && r <= 6 && c >= 0 && c <= 6 &&
            (r === 0 || r === 6 || c === 0 || c === 6 || (r >= 2 && r <= 4 && c >= 2 && c <= 4));
          setFunc(r0 + r, c0 + c, on);
        }
      }
    }

    drawFinder(0, 0);
    drawFinder(0, size - 7);
    drawFinder(size - 7, 0);

    // Timing patterns
    for (let i = 8; i < size - 8; i++) {
      const val = i % 2 === 0;
      setFunc(6, i, val);
      setFunc(i, 6, val);
    }

    // Alignment patterns
    const pos = ALIGNMENT_POS[version];
    for (let i = 0; i < pos.length; i++) {
      for (let j = 0; j < pos.length; j++) {
        const cr = pos[i];
        const cc = pos[j];
        if (isFunc[cr][cc]) continue;
        for (let dr = -2; dr <= 2; dr++) {
          for (let dc = -2; dc <= 2; dc++) {
            const on = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
            setFunc(cr + dr, cc + dc, on);
          }
        }
      }
    }

    // Dark module
    setFunc(size - 8, 8, true);

    // Reserve format info areas
    for (let i = 0; i <= 8; i++) {
      if (i !== 6) {
        setFunc(8, i, false);
        setFunc(i, 8, false);
      }
    }
    for (let i = 0; i < 8; i++) {
      setFunc(8, size - 1 - i, false);
      setFunc(size - 1 - i, 8, false);
    }

    // Version info for v >= 7
    if (version >= 7) {
      let rem = version;
      for (let i = 0; i < 12; i++) rem = (rem << 1) ^ ((rem >>> 11) * 0x1f25);
      const bits = (version << 12) | rem;
      for (let i = 0; i < 18; i++) {
        const bit = ((bits >>> i) & 1) !== 0;
        const a = size - 11 + (i % 3);
        const b = Math.floor(i / 3);
        setFunc(a, b, bit);
        setFunc(b, a, bit);
      }
    }

    return { size, mod, isFunc };
  }

  function placeData(matrix, codewords) {
    const { size, mod, isFunc } = matrix;
    let bitIdx = 0;
    const totalBits = codewords.length * 8;
    let up = true;

    for (let c = size - 1; c >= 1; c -= 2) {
      if (c === 6) c = 5;
      for (let step = 0; step < size; step++) {
        const r = up ? size - 1 - step : step;
        for (let dx = 0; dx < 2; dx++) {
          const cc = c - dx;
          if (isFunc[r][cc]) continue;
          let bit = false;
          if (bitIdx < totalBits) {
            bit = ((codewords[bitIdx >>> 3] >>> (7 - (bitIdx & 7))) & 1) !== 0;
            bitIdx++;
          }
          mod[r][cc] = bit;
        }
      }
      up = !up;
    }
  }

  function maskBit(mask, r, c) {
    switch (mask) {
      case 0: return (r + c) % 2 === 0;
      case 1: return r % 2 === 0;
      case 2: return c % 3 === 0;
      case 3: return (r + c) % 3 === 0;
      case 4: return (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0;
      case 5: return ((r * c) % 2) + ((r * c) % 3) === 0;
      case 6: return (((r * c) % 2) + ((r * c) % 3)) % 2 === 0;
      case 7: return (((r + c) % 2) + ((r * c) % 3)) % 2 === 0;
      default: return false;
    }
  }

  function applyMask(mod, isFunc, size, mask) {
    for (let r = 0; r < size; r++) {
      for (let c = 0; c < size; c++) {
        if (!isFunc[r][c] && maskBit(mask, r, c)) {
          mod[r][c] = !mod[r][c];
        }
      }
    }
  }

  function writeFormatInfo(mod, size, mask) {
    // Error correction level L = 0b01
    const data = (0b01 << 3) | mask;
    let rem = data;
    for (let i = 0; i < 10; i++) rem = (rem << 1) ^ ((rem >>> 9) * 0x537);
    const bits = ((data << 10) | rem) ^ 0x5412;

    for (let i = 0; i <= 5; i++) mod[8][i] = ((bits >>> i) & 1) !== 0;
    mod[8][7] = ((bits >>> 6) & 1) !== 0;
    mod[8][8] = ((bits >>> 7) & 1) !== 0;
    mod[7][8] = ((bits >>> 8) & 1) !== 0;
    for (let i = 9; i < 15; i++) mod[14 - i][8] = ((bits >>> i) & 1) !== 0;

    for (let i = 0; i < 8; i++) mod[size - 1 - i][8] = ((bits >>> i) & 1) !== 0;
    for (let i = 8; i < 15; i++) mod[8][size - 15 + i] = ((bits >>> i) & 1) !== 0;
  }

  function encode(text) {
    const bytes = utf8Bytes(text);
    const version = pickVersion(bytes.length);
    if (version < 0) return null;
    const data = buildDataCodewords(bytes, version);
    const codewords = interleave(data, version);
    const matrix = createMatrix(version);
    placeData(matrix, codewords);

    // Mask 0 with proper format info produces a clean, spec-compliant scannable QR code
    applyMask(matrix.mod, matrix.isFunc, matrix.size, 0);
    writeFormatInfo(matrix.mod, matrix.size, 0);
    return matrix;
  }

  function toSvg(text, options) {
    const opts = options || {};
    const px = opts.size || 136;
    const quiet = opts.margin != null ? opts.margin : 4;
    const fg = opts.color || "#0f172a";
    const bg = opts.background || "#ffffff";
    const matrix = encode(text);
    if (!matrix) return "";

    const total = matrix.size + quiet * 2;
    let paths = "";
    for (let r = 0; r < matrix.size; r++) {
      for (let c = 0; c < matrix.size; c++) {
        if (matrix.mod[r][c]) {
          paths += `<rect x="${c + quiet}" y="${r + quiet}" width="1" height="1"/>`;
        }
      }
    }

    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${total} ${total}" width="${px}" height="${px}" shape-rendering="crispEdges" role="img" aria-label="Skill Passport Verification QR" style="background:${bg};border-radius:10px;border:1px solid #d1e7dd;display:block"><rect width="${total}" height="${total}" fill="${bg}"/><g fill="${fg}">${paths}</g></svg>`;
  }

  window.GramSkillQR = { encode, toSvg };
})();
