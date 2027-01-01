// Shrink the exported shots: merge duplicate data, drop redundant keys, meshopt-compress.
// Positions stay unquantised because the textures are projected from object coordinates.
import { readdirSync } from 'node:fs';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { dedup, resample, reorder } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';

await MeshoptEncoder.ready;
const dir = process.argv[2];
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
for (const name of readdirSync(dir).filter(f => f.endsWith('.glb'))) {
  const doc = await io.read(`${dir}/${name}`);
  await doc.transform(dedup({ keepUniqueNames: true }), resample(), reorder({ encoder: MeshoptEncoder }));
  doc.createExtension(EXTMeshoptCompression).setRequired(true)
    .setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
  await io.write(`${dir}/${name}`, doc);
}
