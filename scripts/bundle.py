"""Run from the project root. Stable timestamps and uncompressed storage make builds reproducible."""
import json,hashlib,zipfile,sys
from pathlib import Path

name = 'instapilot-instagram-mcp'
meta = json.loads(Path('manifest.json').read_text())
version = meta['version']
files = ['manifest.json','run_mcp.py','pyproject.toml','brand.example.json','assets/study0.mp4','assets/study1.mp4']
files += [str(p.as_posix()) for p in Path('pilot').glob('*.py')]
files += [str(p.as_posix()) for p in Path('skills').glob('*/SKILL.md')]
out=Path('instapilot.mcpb')
with zipfile.ZipFile(out,'w') as z:
    for filename in sorted(files):
        info=zipfile.ZipInfo(filename)
        info.create_system=3
        info.external_attr=0o100644<<16
        z.writestr(info,Path(filename).read_bytes())
digest=hashlib.sha256(out.read_bytes()).hexdigest()
url=meta['repository']['url']
server={
    '$schema':'https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json',
    'name':'io.github.thecoder201061/'+name,
    'title':'InstaPilot',
    'description':meta['description'],
    'repository':{'url':url,'source':'github'},
    'websiteUrl':meta['homepage'],
    'version':version,
    'packages':[{'registryType':'mcpb','identifier':f'{url}/releases/download/v{version}/instapilot.mcpb',
                 'fileSha256':digest,'transport':{'type':'stdio'}}]
}
target=Path('server.json')
if '--check' in sys.argv:
    if json.loads(target.read_text())!=server:
        raise SystemExit('Run python scripts/bundle.py and commit server.json')
else:
    target.write_text(json.dumps(server,indent=2)+'\n')
print(digest)
