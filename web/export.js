// Render every frame offline (not a screen recording) and pack it with the soundtrack into an MP4.
import { Muxer, ArrayBufferTarget } from 'mp4-muxer';

async function supported(Encoder, configs) {
  for (const [name, config] of configs) {
    try {
      if ((await Encoder.isConfigSupported(config)).supported) return [name, config];
    } catch { /* try the next one */ }
  }
  return null;
}

function save(blob, name) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}

export async function exportVideo({ canvas, audioBuffer, renderFrame, fps, duration, onProgress }) {
  if (!window.VideoEncoder || !window.AudioEncoder) throw new Error('this browser has no WebCodecs. Use a current Chrome or Edge on a computer.');
  const width = canvas.width, height = canvas.height;
  const base = { width, height, bitrate: fps > 30 ? 20e6 : 14e6, framerate: fps };
  const video = await supported(VideoEncoder, [
    ['avc', { ...base, codec: 'avc1.64002a' }], ['avc', { ...base, codec: 'avc1.4d002a' }], ['avc', { ...base, codec: 'avc1.42002a' }],
    ['vp9', { ...base, codec: 'vp09.00.41.08' }],
  ]);
  const rate = { sampleRate: audioBuffer.sampleRate, numberOfChannels: audioBuffer.numberOfChannels, bitrate: 192000 };
  const sound = await supported(AudioEncoder, [['aac', { ...rate, codec: 'mp4a.40.2' }], ['opus', { ...rate, codec: 'opus' }]]);
  if (!video || !sound) throw new Error('this browser cannot encode video at 1080×1920. Use Chrome or Edge.');

  const muxer = new Muxer({
    target: new ArrayBufferTarget(), fastStart: 'in-memory', firstTimestampBehavior: 'offset',
    video: { codec: video[0], width, height, frameRate: fps },
    audio: { codec: sound[0], sampleRate: rate.sampleRate, numberOfChannels: rate.numberOfChannels },
  });
  let failure = null;
  const fail = e => { failure = e; };
  const ve = new VideoEncoder({ output: (chunk, meta) => muxer.addVideoChunk(chunk, meta), error: fail });
  ve.configure(video[1]);
  const ae = new AudioEncoder({ output: (chunk, meta) => muxer.addAudioChunk(chunk, meta), error: fail });
  ae.configure(sound[1]);

  const total = Math.round(duration * fps);
  for (let i = 0; i < total; i++) {
    if (failure) throw failure;
    renderFrame(i / fps);
    const frame = new VideoFrame(canvas, { timestamp: Math.round(i * 1e6 / fps), duration: Math.round(1e6 / fps) });
    ve.encode(frame, { keyFrame: i % (fps * 2) === 0 });
    frame.close();
    onProgress(i / total);
    do { await new Promise(r => setTimeout(r)); } while (ve.encodeQueueSize > 3);
  }

  const length = Math.min(audioBuffer.length, Math.round(duration * audioBuffer.sampleRate)), step = 4800;
  for (let at = 0; at < length; at += step) {
    const n = Math.min(step, length - at), data = new Float32Array(n * rate.numberOfChannels);
    for (let c = 0; c < rate.numberOfChannels; c++) data.set(audioBuffer.getChannelData(c).subarray(at, at + n), c * n);
    const chunk = new AudioData({ format: 'f32-planar', sampleRate: rate.sampleRate, numberOfChannels: rate.numberOfChannels,
      numberOfFrames: n, timestamp: Math.round(at * 1e6 / rate.sampleRate), data });
    ae.encode(chunk);
    chunk.close();
  }
  await ve.flush();
  await ae.flush();
  if (failure) throw failure;
  muxer.finalize();
  save(new Blob([muxer.target.buffer], { type: 'video/mp4' }), `dir-brasek-naas_${width}x${height}_${fps}fps.mp4`);
  onProgress(1);
}
