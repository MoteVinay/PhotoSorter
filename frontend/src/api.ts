export const apiUrl = (path: string) =>
  `/api${path.startsWith('/') ? path : `/${path}`}`

export const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value)

const readErrorMessage = async (response: Response) => {
  const body = await response.text()
  if (!body) return `Request failed (${response.status}).`

  try {
    const payload: unknown = JSON.parse(body)
    if (isRecord(payload) && typeof payload.detail === 'string') {
      return payload.detail
    }
  } catch {
    return body
  }

  return `Request failed (${response.status}).`
}

export const requestJson = async (
  path: string,
  init?: RequestInit,
): Promise<unknown> => {
  const response = await fetch(apiUrl(path), init)
  if (!response.ok) {
    throw new Error(await readErrorMessage(response))
  }

  return response.json()
}
