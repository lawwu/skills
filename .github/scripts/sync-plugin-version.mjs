// Changesets writes the version to package.json only. Copy it to plugin.json, where Claude Code
// reads it, and to package-lock.json.
import { readFileSync, writeFileSync } from "node:fs";

const read = (file) => JSON.parse(readFileSync(file, "utf8"));
const write = (file, data) => writeFileSync(file, `${JSON.stringify(data, null, 2)}\n`);

const { version } = read("package.json");

const pluginFile = "plugins/lawwu-skills/.claude-plugin/plugin.json";
const { name, version: _old, ...rest } = read(pluginFile);
write(pluginFile, { name, version, ...rest });

const lock = read("package-lock.json");
lock.version = version;
lock.packages[""].version = version;
write("package-lock.json", lock);

console.log(`plugin.json and package-lock.json are at ${version}`);
