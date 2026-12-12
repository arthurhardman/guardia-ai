import { BrowserRouter, Route, Routes } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Layout } from './components/Layout'
import { UltimaAnaliseProvider } from './ultimaAnalise'
import Atendimento from './pages/Atendimento'
import Protocolos from './pages/Protocolos'
import Auditoria from './pages/Auditoria'
import Bastidores from './pages/Bastidores'

export const queryClient = new QueryClient({ defaultOptions: { queries: { staleTime: 10_000 } } })

export function Rotas() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Atendimento />} />
        <Route path="protocolos" element={<Protocolos />} />
        <Route path="auditoria" element={<Auditoria />} />
        <Route path="bastidores" element={<Bastidores />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <UltimaAnaliseProvider>
        <BrowserRouter><Rotas /></BrowserRouter>
      </UltimaAnaliseProvider>
    </QueryClientProvider>
  )
}
