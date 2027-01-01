// Fondo de tinta líquida de las pantallas de entrada. Adaptado de "Warp" de Paper Shaders
// (https://shaders.paper.design/warp, licencia Apache-2.0), con los colores de Argos.
import { useEffect, useRef } from 'react'

const VERTICES = `attribute vec2 a_position;
void main() { gl_Position = vec4(a_position, 0.0, 1.0); }`

const PIXELES = `#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif
uniform vec3 u_colors[4];
uniform vec2 u_resolution;
uniform float u_time;

float hash21(vec2 p) {
#ifndef GL_FRAGMENT_PRECISION_HIGH
  p = mod(p, 31.0);
#endif
  p = fract(p * vec2(234.34, 435.345));
  p += dot(p, p + 34.23);
  return fract(p.x * p.y);
}
float grainHash(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
             mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x), u.y);
}
float fbm(vec2 p) {
  float v = 0.0, a = 0.5;
  for (int i = 0; i < 5; i++) {
    v += a * noise(p);
    p = p * 2.03 + vec2(17.0, 9.2);
    a *= 0.5;
  }
  return v;
}
vec3 palette(float x) {
  float f = clamp(x, 0.0, 1.0) * 3.0;
  vec3 col = mix(u_colors[0], u_colors[1], smoothstep(0.0, 1.0, clamp(f, 0.0, 1.0)));
  col = mix(col, u_colors[2], smoothstep(0.0, 1.0, clamp(f - 1.0, 0.0, 1.0)));
  return mix(col, u_colors[3], smoothstep(0.0, 1.0, clamp(f - 2.0, 0.0, 1.0)));
}
void main() {
  vec2 p = (gl_FragCoord.xy - 0.5 * u_resolution) / min(u_resolution.x, u_resolution.y);
  p *= 1.7;
  float cr = cos(1.2915), sr = sin(1.2915);
  p = mat2(cr, -sr, sr, cr) * p;
  p += 0.3 * (vec2(fbm(p * 3.68 + 1.0), fbm(p * 3.68 + vec2(5.2, 1.3))) - 0.5);
  vec2 q = p;
  q += vec2(fbm(q * 1.8 + u_time * 0.08), fbm(q * 1.8 - u_time * 0.06 + 6.1)) * 1.354;
  vec3 col = palette(0.5 + 0.5 * sin((q.x + q.y * 0.55) * 10.88 + u_time * 0.35));
  col = (col - 0.5) * 1.005 + 0.5;
  col += (grainHash(gl_FragCoord.xy + vec2(17.0, 31.0)) - 0.5) * 0.063;
  gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}`

// --fondo, --acento, --superficie y un turquesa oscuro.
const COLORES = ['#0F1115', '#14B8A6', '#181C23', '#0F766E']
const rgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)

/** Llena a su contenedor. Sin WebGL queda el fondo liso; con movimiento reducido, un cuadro fijo. */
export function Tinta() {
  const caja = useRef<HTMLDivElement>(null)

  useEffect(() => {
    // El lienzo se crea acá: al desmontar se libera su contexto y no se puede volver a usar.
    const lienzo = document.createElement('canvas')
    const gl = lienzo.getContext('webgl', { antialias: false })
    if (!gl) return
    const programa = gl.createProgram()!
    for (const [tipo, fuente] of [[gl.VERTEX_SHADER, VERTICES], [gl.FRAGMENT_SHADER, PIXELES]] as const) {
      const s = gl.createShader(tipo)!
      gl.shaderSource(s, fuente)
      gl.compileShader(s)
      gl.attachShader(programa, s)
    }
    gl.linkProgram(programa)
    if (!gl.getProgramParameter(programa, gl.LINK_STATUS)) {
      console.warn('Tinta:', gl.getProgramInfoLog(programa))
      return
    }
    gl.useProgram(programa)
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer())
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW)
    const posicion = gl.getAttribLocation(programa, 'a_position')
    gl.enableVertexAttribArray(posicion)
    gl.vertexAttribPointer(posicion, 2, gl.FLOAT, false, 0, 0)
    gl.uniform3fv(gl.getUniformLocation(programa, 'u_colors'), new Float32Array(COLORES.flatMap(rgb)))
    const medida = gl.getUniformLocation(programa, 'u_resolution')
    const tiempo = gl.getUniformLocation(programa, 'u_time')
    caja.current!.append(lienzo)

    const quieto = matchMedia('(prefers-reduced-motion: reduce)')
    const inicio = performance.now()
    let cuadro = 0
    const dibujar = (ahora: number) => {
      const densidad = Math.min(devicePixelRatio || 1, 2)
      const { clientWidth, clientHeight } = lienzo
      // Tope de 2 millones de píxeles para no castigar la placa en pantallas grandes.
      const escala = densidad * Math.min(1, Math.sqrt(2e6 / Math.max(1, clientWidth * clientHeight * densidad ** 2)))
      const ancho = Math.max(1, Math.round(clientWidth * escala))
      const alto = Math.max(1, Math.round(clientHeight * escala))
      if (lienzo.width !== ancho || lienzo.height !== alto) {
        lienzo.width = ancho
        lienzo.height = alto
        gl.viewport(0, 0, ancho, alto)
      }
      gl.uniform2f(medida, ancho, alto)
      gl.uniform1f(tiempo, quieto.matches ? 0 : ((ahora - inicio) / 1000) * 1.069)
      gl.drawArrays(gl.TRIANGLES, 0, 3)
      cuadro = quieto.matches ? 0 : requestAnimationFrame(dibujar)
    }
    const pedir = () => {
      cancelAnimationFrame(cuadro)
      cuadro = requestAnimationFrame(dibujar)
    }
    const medidas = new ResizeObserver(pedir)
    medidas.observe(lienzo)
    quieto.addEventListener('change', pedir)

    return () => {
      cancelAnimationFrame(cuadro)
      medidas.disconnect()
      quieto.removeEventListener('change', pedir)
      gl.getExtension('WEBGL_lose_context')?.loseContext()
      lienzo.remove()
    }
  }, [])

  return <div ref={caja} className="tinta" aria-hidden="true" />
}
