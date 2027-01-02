// Changesets writes each version to the plugin's package.json only. Copy it to plugin.json, where
// Claude Code reads it, and to package-lock.json.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";

const read = (file) => JSON.parse(readFileSync(file, "utf8"));
const write = (file, data) => writeFileSync(file, `${JSON.stringify(data, null, 2)}\n`);

const lock = read("package-lock.json");
for (const plugin of readdirSync("plugins")) {
  const { version } = read(`plugins/${plugin}/package.json`);
  const pluginFile = `plugins/${plugin}/.claude-plugin/plugin.json`;
  const { name, version: _old, ...rest } = read(pluginFile);
  write(pluginFile, { name, version, ...rest });
  lock.packages[`plugins/${plugin}`].version = version;
  console.log(`${plugin} is at ${version}`);
}
write("package-lock.json", lock);
