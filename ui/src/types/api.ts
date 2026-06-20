export interface ModelInfo {
  name: string
  size: number
}

export interface ModelsResponse {
  models: ModelInfo[]
  current: string
}

export interface Config {
  provider: string
  model_name: string
  temperature: number
  critic_threshold: number
  max_retries: number
  output_dir: string
  [key: string]: unknown
}
export interface KBFeature {
  name: string
  files: string[]
}

export interface KBFile {
  name: string
  slug?: string
  path: string
  size: number
  modified: string
  features?: KBFeature[]
}

export interface KBFilesResponse {
  files: KBFile[]
}

export interface KBFileContentResponse {
  content: string
  features?: KBFeature[]
}

export interface RunsResponse {
  runs: {
    run_id: string
    status: string
    output_path: string | null
    error: string | null
    pipeline_state: any // PipelineStateSnapshot
  }[]
}

export interface GenerateResponse {
  run_id: string
  topic: string
  status: string
}
