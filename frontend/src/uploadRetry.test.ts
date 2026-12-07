import { describe, it, expect, vi } from 'vitest';
import { readUploadStatus } from './uploadRetry';
describe('upload status recovery', () => {
  it('recovers a transient network failure', async () => {
    const read = vi.fn().mockRejectedValueOnce(new TypeError('network')).mockResolvedValueOnce({ready: true});
    expect(await readUploadStatus(read)).toEqual({ready: true});
    expect(read).toHaveBeenCalledTimes(2);
  });
  it('does not retry application errors', async () => {
    const read = vi.fn().mockRejectedValue(new Error('denied'));
    await expect(readUploadStatus(read)).rejects.toThrow('denied');
    expect(read).toHaveBeenCalledTimes(1);
  });
  it('does not start after cancellation', async () => {
    const controller = new AbortController(); controller.abort();
    const read = vi.fn();
    await expect(readUploadStatus(read, controller.signal)).rejects.toThrow();
    expect(read).not.toHaveBeenCalled();
  });
});
