import { afterEach, describe, expect, it, vi } from 'vitest';
import { v3Api } from '../api';

const event = {job_id:'job-1',stage:'COMPLETED',event_type:'job.completed',event_id:7,
  progress_pct:100,is_terminal:true,payload:{}};

function session() {
  vi.stubGlobal('sessionStorage',{getItem:()=>JSON.stringify({access_token:'local-test',expires_at:Date.now()+60000})});
}

afterEach(()=>vi.unstubAllGlobals());

describe('Theo dõi tác vụ đã lưu',()=>{
  it('uses a real persisted event after SSE interruption', async()=>{
    session();
    const fetch=vi.fn().mockResolvedValueOnce(new Response('',{status:503}))
      .mockResolvedValueOnce(Response.json({last_event:event}));
    vi.stubGlobal('fetch',fetch);
    const onEvent=vi.fn();
    const close=v3Api.subscribeJobEvents(event.job_id,onEvent);
    try {
      await vi.waitFor(()=>expect(onEvent).toHaveBeenCalledWith({...event,transport:'poll'}));
      expect(fetch.mock.calls.map(c=>c[0])).toEqual(['/api/v3/jobs/job-1/events','/api/v3/jobs/job-1']);
      expect(fetch.mock.calls[1][1].headers.get('Authorization')).toBe('Bearer local-test');
    } finally { close(); }
  });

  it('does not replay a duplicate or a different job',async()=>{
    session();
    const records=[{...event,job_id:'job-2'},{...event,is_terminal:false,event_id:6},
      {...event,is_terminal:false,event_id:6},event];
    const fetch=vi.fn().mockResolvedValue(new Response(records.map(r=>'data: '+JSON.stringify(r)+'\n\n').join('')));
    vi.stubGlobal('fetch',fetch);
    const onEvent=vi.fn();
    const close=v3Api.subscribeJobEvents(event.job_id,onEvent);
    try {
      await vi.waitFor(()=>expect(onEvent).toHaveBeenCalledTimes(2));
      expect(onEvent.mock.calls.map(c=>c[0].event_id)).toEqual([6,7]);
      expect(fetch).toHaveBeenCalledTimes(1);
    } finally { close(); }
  });

  it.each([401,403,404])('stops recovery on HTTP %i',async(status)=>{
    session();
    const fetch=vi.fn().mockResolvedValue(new Response('',{status}));
    vi.stubGlobal('fetch',fetch);
    const onEvent=vi.fn();
    const onError=vi.fn();
    const close=v3Api.subscribeJobEvents(event.job_id,onEvent,onError);
    try {
      await vi.waitFor(()=>expect(onError).toHaveBeenCalledOnce());
      expect(onEvent).not.toHaveBeenCalled();
      expect(fetch).toHaveBeenCalledOnce();
    } finally { close(); }
  });
});
