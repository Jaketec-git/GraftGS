// Adapter for the supplied native equations. WebGL sorting and quantization still
// differ from the CUDA renderer; this is explicitly a browser preview.
export const corner = `
uniform vec4 viewport_size;
void computeCovariance(vec4 rotation, vec3 scale, out vec3 covA, out vec3 covB) {
    mat3 rot = quatToMat3(rotation);
    mat3 M = transpose(mat3(scale.x * rot[0], scale.y * rot[1], scale.z * rot[2]));
    covA = vec3(dot(M[0], M[0]), dot(M[0], M[1]), dot(M[0], M[2]));
    covB = vec3(dot(M[1], M[1]), dot(M[1], M[2]), dot(M[2], M[2]));
}
bool initCorner(SplatSource source, SplatCenter center, out SplatCorner corner) {
    if (center.view.z >= -0.2) return false;
    vec3 covA, covB;
    computeCovariance(getRotation(), getScale(), covA, covB);
    mat3 V = mat3(covA.x,covA.y,covA.z,covA.y,covB.x,covB.y,covA.z,covB.y,covB.z);
    vec3 v = center.view;
    vec2 focal = 0.5 * viewport_size.xy * vec2(center.projMat00, center.projMat11);
    vec2 limit = 1.3 / abs(vec2(center.projMat00, center.projMat11));
    v.xy = clamp(v.xy / v.z, -limit, limit) * v.z;
    vec2 j1 = focal / v.z, j2 = -j1 / v.z * v.xy;
    mat3 J = mat3(j1.x,0.,j2.x,0.,j1.y,j2.y,0.,0.,0.);
    mat3 T = transpose(mat3(center.modelView)) * J;
    mat3 cov = transpose(T) * V * T;
    float a = cov[0][0], b = cov[0][1], c = cov[1][1];
    float det = max(1e-6, a*c-b*b);
    if (det <= 1e-6) return false;
    corner.dlen = sqrt(det / (det+1e-6) + 1e-6);
    float mid = 0.5*(a+c), r = length(vec2(0.5*(a-c),b));
    float l1 = max(mid+r,1e-8), l2 = max(mid-r,1e-8);
    vec2 axis = abs(b)>1e-10 ? normalize(vec2(b,l1-a)) : (a>=c ? vec2(1.,0.) : vec2(0.,1.));
    vec2 axis2 = vec2(-axis.y,axis.x);
    // exp(-0.5*r*r) reaches the native 1/255 alpha threshold at sqrt(2*ln(255)).
    corner.uv = source.cornerUV * 3.33;
    vec2 pixels = corner.uv.x*sqrt(l1)*axis + corner.uv.y*sqrt(l2)*axis2;
    corner.offset = vec3(2.0*pixels*viewport_size.zw*center.proj.w,0.);
    return true;
}`;

export const vertex = `
#include "gsplatCommonVS"
varying highp vec2 gaussianUV;
varying highp vec4 gaussianColor;
void main(void) {
    SplatSource source;
    gl_Position = vec4(0.,0.,2.,1.);
    if (!initSource(source)) return;
    vec3 p = getCenter();
    SplatCenter center;
    center.modelCenterOriginal = p;
    center.modelCenterModified = p;
    if (!initCenter(p,center)) return;
    SplatCorner corner;
    if (!initCorner(source,center,corner)) return;
    vec4 color = getColor();
    color.a *= corner.dlen;
    if (color.a < 1.0/255.0) return;
    vec3 dir = normalize(center.view * mat3(center.modelView));
    vec3 sh[SH_COEFFS]; float scale;
    readSHData(sh,scale);
    color.rgb += evalSH(sh,dir)*scale;
    gaussianColor = vec4(max(color.rgb,vec3(0.)),color.a);
    gaussianUV = corner.uv;
    gl_Position = center.proj + vec4(corner.offset,0.);
}`;

export const fragment = `
varying highp vec2 gaussianUV;
varying highp vec4 gaussianColor;
void main(void) {
    float alpha = min(0.99, gaussianColor.a * exp(-0.5 * dot(gaussianUV,gaussianUV)));
    if (alpha < 1.0/255.0) discard;
    gl_FragColor = vec4(gaussianColor.rgb*alpha,alpha);
}`;

export function shChunk(ranges) {
  let s = `vec4 unpackSH(uint value) {return vec4((uvec4(value)>>uvec4(0u,8u,16u,24u))&255u)/127.0-1.0;}\nvoid readSHData(out vec3 sh[15], out float scale) {\n`;
  for (let c=0;c<3;c++) {
    s += `uvec4 t${c}=loadShTexture${c}();\n`;
    for (let k=0;k<4;k++) s += `vec4 v${c}${k}=unpackSH(t${c}[${k}]);\n`;
  }
  for (let k=0;k<15;k++) s += `sh[${k}]=vec3(v0${k>>2}[${k%4}],v1${k>>2}[${k%4}],v2${k>>2}[${k%4}])*vec3(${[0,1,2].map(c=>Number(ranges[k*3+c]).toExponential(9)).join(',')});\n`;
  return s + 'scale=1.0;\n}';
}
