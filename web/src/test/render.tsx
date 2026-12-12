import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { UltimaAnaliseProvider } from '../ultimaAnalise'
import type { AnaliseOut } from '../api/types'

export function renderApp(ui: ReactNode, { rota = '/', ultima = null }: { rota?: string; ultima?: AnaliseOut | null } = {}) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <UltimaAnaliseProvider inicial={ultima}>
        <MemoryRouter initialEntries={[rota]}>{ui}</MemoryRouter>
      </UltimaAnaliseProvider>
    </QueryClientProvider>,
  )
}
