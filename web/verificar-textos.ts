// Que ninguna traducción pierda una {variable}. Las claves que faltan las frena el compilador.
import { TEXTOS } from './src/textos.ts'

const variables = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join()
const malas = Object.entries(TEXTOS).filter(([es, otros]) =>
  otros.some((o) => !o.trim() || variables(o) !== variables(es)))
if (malas.length) throw new Error(`Traducciones incompletas: ${malas.map(([es]) => es).join(' | ')}`)
