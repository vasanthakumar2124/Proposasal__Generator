import { describe, it, expect, vi, beforeEach } from 'vitest'
import { templatesApi } from './templates'

vi.mock('./client', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  },
}))

import apiClient from './client'

describe('templatesApi', () => {
  beforeEach(() => {
    vi.mocked(apiClient.get).mockReset()
    vi.mocked(apiClient.post).mockReset()
    vi.mocked(apiClient.put).mockReset()
    vi.mocked(apiClient.delete).mockReset()
  })

  it('list calls GET /templates with params', async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    await templatesApi.list({ limit: 10, status: 'active' })
    expect(apiClient.get).toHaveBeenCalledWith('/templates', {
      params: { limit: 10, status: 'active' },
    })
  })

  it('listSystem calls GET /templates/system', async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: [] } as never)
    await templatesApi.listSystem()
    expect(apiClient.get).toHaveBeenCalledWith('/templates/system')
  })

  it('get calls GET /templates/:id', async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: {} } as never)
    await templatesApi.get('abc123')
    expect(apiClient.get).toHaveBeenCalledWith('/templates/abc123')
  })

  it('create calls POST /templates', async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: {} } as never)
    await templatesApi.create({ name: 'New Template', description: 'Test' })
    expect(apiClient.post).toHaveBeenCalledWith('/templates', {
      name: 'New Template',
      description: 'Test',
    })
  })

  it('update calls PUT /templates/:id', async () => {
    vi.mocked(apiClient.put).mockResolvedValue({ data: {} } as never)
    await templatesApi.update('abc123', { name: 'Updated' })
    expect(apiClient.put).toHaveBeenCalledWith('/templates/abc123', { name: 'Updated' })
  })

  it('delete calls DELETE /templates/:id', async () => {
    vi.mocked(apiClient.delete).mockResolvedValue({ data: {} } as never)
    await templatesApi.delete('abc123')
    expect(apiClient.delete).toHaveBeenCalledWith('/templates/abc123')
  })

  it('duplicate calls POST /templates/:id/duplicate', async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: {} } as never)
    await templatesApi.duplicate('abc123')
    expect(apiClient.post).toHaveBeenCalledWith('/templates/abc123/duplicate')
  })

  it('setDefault calls POST /templates/:id/set-default', async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: {} } as never)
    await templatesApi.setDefault('abc123')
    expect(apiClient.post).toHaveBeenCalledWith('/templates/abc123/set-default')
  })

  it('instantiate calls GET /templates/:id/instantiate', async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: {} } as never)
    await templatesApi.instantiate('abc123')
    expect(apiClient.get).toHaveBeenCalledWith('/templates/abc123/instantiate')
  })
})
