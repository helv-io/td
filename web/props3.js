// Static scenery of the 3D battlefield. tools/models/props.py packs many
// props into one glTF file over a shared texture; here they are read and
// given their painted light.

const TYPES = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const SIZES = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };

// Reads a pack. Attributes stay in their packed form. Free of WebGL.
export function parsePack(buf) {
  const dv = new DataView(buf);
  if (dv.getUint32(0, true) !== 0x46546c67) throw new Error("not a glb");
  const jl = dv.getUint32(12, true);
  const json = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, jl)));
  const bin = 28 + jl;
  const view = (i) => { const v = json.bufferViews[i]; return [bin + (v.byteOffset || 0), v]; };
  const read = (i) => {
    const a = json.accessors[i], [off, v] = view(a.bufferView), T = TYPES[a.componentType];
    const n = v.byteStride ? v.byteStride / T.BYTES_PER_ELEMENT : SIZES[a.type];
    return new T(buf, off, a.count * n);
  };
  const meta = JSON.parse(json.scenes[0].extras.td);
  const props = {};
  for (const m of json.meshes) {
    const p = m.primitives[0], A = p.attributes;
    props[m.name] = { name: m.name, at: {}, ...meta[m.name], pos: read(A.POSITION), nrm: read(A.NORMAL), uv: read(A.TEXCOORD_0), col: read(A.COLOR_0), fx: read(A._FX), index: read(p.indices) };
  }
  const img = json.images[0], [off, v] = view(img.bufferView);
  return { props, image: { bytes: new Uint8Array(buf, off, v.byteLength), type: img.mimeType } };
}

export const PACKS = ["nature", "village", "works"];
const loading = new Map();
export function loadPack(key, url = `/assets/v3/props/${key}.glb`) {
  if (!loading.has(url)) {
    const p = fetch(url).then((r) => { if (!r.ok) throw new Error(`could not load ${url}`); return r.arrayBuffer(); }).then(async (buf) => {
      const k = parsePack(buf);
      const blob = new Blob([k.image.bytes], { type: k.image.type });
      k.image = null; k.key = key;
      k.bitmap = await createImageBitmap(blob, { premultiplyAlpha: "none", colorSpaceConversion: "none" }).catch(() => createImageBitmap(blob));
      return k;
    });
    p.catch(() => loading.delete(url));
    loading.set(url, p);
  }
  return loading.get(url);
}

// The light props take. `fx` is sway, glow, leaf, snow.
export const PROP_GLSL = `
vec3 propLight(vec3 base, vec3 n, vec4 fx, vec3 L, vec3 V, vec3 key, float sun, float snow){
  float leaf=fx.z;
  if(snow>0.0){
    float s=smoothstep(0.45,0.75,n.y+(dot(base,vec3(0.33))-0.4)*0.6)*fx.w*snow;
    base=mix(base,vec3(0.86,0.9,0.98),s);
  }
  float d=dot(n,L);
  float wrap=clamp((d+mix(0.3,0.55,leaf))/mix(1.3,1.55,leaf),0.0,1.0);
  float lit=mix(wrap*wrap*(3.0-2.0*wrap),smoothstep(0.38,0.62,wrap),0.4*(1.0-leaf*0.6))*sun;
  vec3 amb=mix(vec3(0.46,0.36,0.34),vec3(0.54,0.58,0.76),n.y*0.5+0.5);
  vec3 shadeC=base*amb*1.08; shadeC=mix(vec3(dot(shadeC,vec3(0.33))),shadeC,1.2);
  vec3 col=mix(shadeC,base*key*1.1+base*amb*0.25,lit);
  float rim=pow(1.0-clamp(abs(dot(n,V)),0.0,1.0),3.0);
  col+=rim*smoothstep(0.0,0.8,d)*vec3(0.5,0.38,0.2)*0.45*sun*(0.4+base);
  return mix(col,min(base*1.3+0.1,vec3(1.0)),fx.y);
}`;
