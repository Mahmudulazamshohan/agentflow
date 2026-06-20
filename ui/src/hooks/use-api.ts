import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import apiClient from '@/lib/api-client'
import type {
  ModelsResponse,
  Config,
  KBFilesResponse,
  KBFileContentResponse,
  RunsResponse,
  GenerateResponse,
} from '@/types/api'

// Fetch available models
export function useModelsQuery() {
  return useQuery<ModelsResponse>({
    queryKey: ['models'],
    queryFn: async () => {
      const { data } = await apiClient.get<ModelsResponse>('/api/models')
      return data
    },
  })
}

// Fetch pipeline configuration
export function useConfigQuery() {
  return useQuery<Config>({
    queryKey: ['config'],
    queryFn: async () => {
      const { data } = await apiClient.get<Config>('/api/config')
      return data
    },
  })
}

// Check backend server health
export function useHealthQuery() {
  return useQuery<{ status: string } | any>({
    queryKey: ['health'],
    queryFn: async () => {
      const { data } = await apiClient.get('/api/health')
      return data
    },
    refetchInterval: 10000, // Refresh every 10s
    retry: 1,
  })
}

// Fetch generated files
export function useKBFilesQuery() {
  return useQuery<KBFilesResponse>({
    queryKey: ['kb-files'],
    queryFn: async () => {
      const { data } = await apiClient.get<KBFilesResponse>('/api/kb')
      return data
    },
  })
}

// Fetch single generated file content
export function useKBFileContentQuery(filename: string | null) {
  return useQuery<KBFileContentResponse>({
    queryKey: ['kb-content', filename],
    queryFn: async () => {
      if (!filename) throw new Error('Filename is required')
      const { data } = await apiClient.get<KBFileContentResponse>(
        `/api/kb/${encodeURIComponent(filename)}`
      )
      return data
    },
    enabled: !!filename,
  })
}

// Fetch list of pipeline runs
export function useRunsQuery() {
  return useQuery<RunsResponse>({
    queryKey: ['runs'],
    queryFn: async () => {
      const { data } = await apiClient.get<RunsResponse>('/api/runs')
      return data
    },
  })
}

// Start a new run
export function useGenerateRunMutation() {
  const queryClient = useQueryClient()
  return useMutation<GenerateResponse, Error, { topic: string; model?: string; force?: boolean }>({
    mutationFn: async ({ topic, model, force }) => {
      const { data } = await apiClient.post<GenerateResponse>('/api/generate', {
        topic,
        model,
        force: force ?? false,
      })
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['runs'] })
    },
  })
}

// Stop an active run
export function useStopRunMutation() {
  const queryClient = useQueryClient()
  return useMutation<{ stopped: string }, Error, string>({
    mutationFn: async (runId) => {
      const { data } = await apiClient.post<{ stopped: string }>(`/api/runs/${runId}/stop`)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['runs'] })
    },
  })
}

// Delete a run
export function useDeleteRunMutation() {
  const queryClient = useQueryClient()
  return useMutation<{ deleted: string }, Error, string>({
    mutationFn: async (runId) => {
      const { data } = await apiClient.delete<{ deleted: string }>(`/api/runs/${runId}/delete`)
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['runs'] })
    },
  })
}
