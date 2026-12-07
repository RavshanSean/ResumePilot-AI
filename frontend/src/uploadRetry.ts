// Retry only read-only upload status requests. Never blindly replay writes.
export async function readUploadStatus<T>(read: () => Promise<T>, signal?: AbortSignal): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    signal?.throwIfAborted();
    try {
      const result = await read();
      signal?.throwIfAborted();
      return result;
    } catch (error) {
      signal?.throwIfAborted();
      if (!(error instanceof TypeError) || attempt >= 2) throw error;
      await new Promise<void>(resolve => setTimeout(resolve, 250 * (attempt + 1)));
    }
  }
}
