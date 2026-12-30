// Parse the supplied snapshot with the project's installed Rolldown parser.
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import path from "node:path";
import { readFileSync } from "node:fs";

const resolve = createRequire(path.resolve("package.json")).resolve;
const { parseSync } = await import(pathToFileURL(resolve("rolldown/utils")));
const files = JSON.parse(readFileSync(0, "utf8"));
const edges = [];
const warnings = [];
const extensions = [".ts", ".tsx", ".js", ".jsx", ".mts", ".mjs"];

function link(file, specifier) {
    if (!specifier?.startsWith(".")) return;
    const base = path.posix.join(path.posix.dirname(file), specifier);
    const bare = base.replace(/\.(?:js|mjs|jsx)$/, "");
    const candidates = [base, ...extensions.map(ext => bare + ext),
        ...extensions.map(ext => base + "/index" + ext)];
    const target = candidates.find(name => Object.hasOwn(files, name));
    if (target && target !== file) edges.push([file, target]);
}

function visit(file, text, node, parent) {
    if (!node || typeof node !== "object") return;
    if (Array.isArray(node)) {
        for (const entry of node) visit(file, text, entry, parent);
        return;
    }
    if (!node.type) return;
    if (["ImportDeclaration", "ExportNamedDeclaration", "ExportAllDeclaration",
        "ImportExpression"].includes(node.type)) link(file, node.source?.value);
    if (["FunctionDeclaration", "FunctionExpression", "ArrowFunctionExpression"].includes(node.type)) {
        const lines = text.slice(node.start, node.end).split("\n").length;
        const name = node.id?.name ?? parent?.id?.name ?? parent?.key?.name ?? "callback";
        if (lines > 50) warnings.push(`${file}: ${name} spans ${lines} lines`);
    }
    for (const child of Object.values(node)) visit(file, text, child, node);
}

for (const [file, text] of Object.entries(files)) {
    const result = parseSync(file, text);
    if (result.errors.length) throw new Error(`Cannot parse ${file}`);
    const classes = result.program.body.filter(node =>
        (node.declaration ?? node).type === "ClassDeclaration");
    if (classes.length > 1) warnings.push(`${file}: ${classes.length} top-level classes`);
    visit(file, text, result.program);
}
process.stdout.write(JSON.stringify({ edges, warnings }));
