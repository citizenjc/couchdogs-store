// Unpacks an Electron app.asar into a directory, so the image can run the
// release from resources/app and apply vacuumtube-music.patch to its source.
// The release's own binary runs this as Node (ELECTRON_RUN_AS_NODE=1), so the
// image needs no extra runtime. The asar layout is a header size pickle, the
// header pickle (a JSON file tree with offsets), then the file contents.
//
// Electron's Node patches fs to read .asar archives, and would try to look up
// the app.asar path inside itself (EISDIR). noAsar reads it as a normal file.
process.noAsar = true

const fs = require('fs')
const path = require('path')

const [archive, outDir] = process.argv.slice(2)
if (!archive || !outDir) {
    console.error('usage: extract-asar.js <app.asar> <out-dir>')
    process.exit(2)
}

const fd = fs.openSync(archive, 'r')
try {
    const sizeBuf = Buffer.alloc(8)
    fs.readSync(fd, sizeBuf, 0, 8, 0)
    const headerSize = sizeBuf.readUInt32LE(4)

    const headerBuf = Buffer.alloc(headerSize)
    fs.readSync(fd, headerBuf, 0, headerSize, 8)
    const stringSize = headerBuf.readUInt32LE(4)
    const header = JSON.parse(headerBuf.subarray(8, 8 + stringSize).toString('utf8'))
    const base = 8 + headerSize

    function walk(node, dir) {
        for (const [name, entry] of Object.entries(node.files || {})) {
            const target = path.join(dir, name)
            if (entry.files) {
                fs.mkdirSync(target, { recursive: true })
                walk(entry, target)
                continue
            }

            fs.mkdirSync(path.dirname(target), { recursive: true })
            if (entry.link) {
                fs.symlinkSync(entry.link, target)
                continue
            }

            const data = Buffer.alloc(entry.size)
            let read = 0
            while (read < entry.size) {
                read += fs.readSync(fd, data, read, entry.size - read,
                    base + Number(entry.offset) + read)
            }
            fs.writeFileSync(target, data)
            if (entry.executable) fs.chmodSync(target, 0o755)
        }
    }

    walk(header, outDir)
} finally {
    fs.closeSync(fd)
}
