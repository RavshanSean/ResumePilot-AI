import { describe, expect, it, vi } from 'vitest';
import { uploadBulk } from './bulkUpload';
describe('bulk upload client', () => {
  const id = 'a'.repeat(48);
  const file = new File(['x'],'resume.pdf');
  const reply = (data: unknown) => new Response(JSON.stringify(data), {status:200});
  it('uploads chunks sequentially and verifies readiness', async () => {
    const request = vi.fn<typeof fetch>().mockResolvedValueOnce(reply({session_id:id,chunks:[[0,1],[1,2]]})).mockResolvedValueOnce(reply({})).mockResolvedValueOnce(reply({})).mockResolvedValueOnce(reply({ready:true,uploaded_count:2,file_count:2}));
    const progress = vi.fn();
    expect(await uploadBulk([file,file],'token',progress,request)).toBe(id);
    expect(progress.mock.calls).toEqual([[1],[2]]);
    expect(request).toHaveBeenCalledTimes(4);
  });
  it('rejects incomplete plans before sending files', async () => {
    const request = vi.fn<typeof fetch>().mockResolvedValueOnce(reply({session_id:id,chunks:[[0,1]]}));
    await expect(uploadBulk([file,file],'token',()=>{},request)).rejects.toThrow('Incomplete chunk plan');
    expect(request).toHaveBeenCalledTimes(1);
  });
});
