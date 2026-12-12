import { createContext, useContext, useState, type ReactNode } from 'react'
import type { AnaliseOut } from './api/types'

// A API não guarda sessão: a "última análise" (usada em Bastidores) vive no navegador.
interface Ctx { ultima: AnaliseOut | null; setUltima: (a: AnaliseOut | null) => void }
const UltimaAnaliseContext = createContext<Ctx>({ ultima: null, setUltima: () => {} })

export function UltimaAnaliseProvider({ children, inicial = null }: { children: ReactNode; inicial?: AnaliseOut | null }) {
  const [ultima, setUltima] = useState<AnaliseOut | null>(inicial)
  return <UltimaAnaliseContext.Provider value={{ ultima, setUltima }}>{children}</UltimaAnaliseContext.Provider>
}

export const useUltimaAnalise = () => useContext(UltimaAnaliseContext)
