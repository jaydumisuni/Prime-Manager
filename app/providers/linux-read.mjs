// Same standalone desktop view schema as the Prime adapter.
// The Python provider owns OS reads; no shell, no Prime socket.
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
import {readFile} from 'node:fs/promises';
import {nativeView} from './linux-view.mjs';
import {decodeNativeSnapshot} from './linux-snapshot.mjs';
const exec=promisify(execFile);
const provider=fileURLToPath(new URL('./linux_native.py',import.meta.url));
const matrix=JSON.parse(await readFile(new URL('../../docs/PM0_UI_AUTHORITY_MATRIX.json',import.meta.url),'utf8'));
const {stdout}=await exec('/usr/bin/python3',[provider,'snapshot'],{timeout:25000,maxBuffer:12*1024*1024,encoding:"buffer"});
process.stdout.write(JSON.stringify(nativeView(matrix,decodeNativeSnapshot(stdout))));
