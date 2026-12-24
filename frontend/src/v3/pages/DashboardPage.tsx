import {useState} from 'react';
import {useQuery, useQueryClient} from '@tanstack/react-query';
import {Link} from 'react-router-dom';
import {FontAwesomeIcon} from '@fortawesome/react-fontawesome';
import {faUserGroup,faBook,faList,faClipboard,faChartBar} from '@fortawesome/free-solid-svg-icons';
import {v3Api} from '../api';
import '../css/AdminOverviewPage.css';

export function DashboardPage(){
  const qc=useQueryClient();
  const [term,setTerm]=useState('');
  const [state,setState]=useState('');
  const sys=useQuery({queryKey:['v3-system'],queryFn:v3Api.getSystemInfo});
  const jobs=useQuery({queryKey:['v3-jobs'],queryFn:v3Api.listJobs,refetchInterval:5000});
  const users=useQuery({queryKey:['v3-users'],queryFn:v3Api.listUsers});
  const questions=useQuery({queryKey:['v3-questions'],queryFn:()=>v3Api.listQuestions()});
  const docs=useQuery({queryKey:['v3-documents','all'],queryFn:()=>v3Api.listDocuments()});
  const subjects=useQuery({queryKey:['v3-subjects'],queryFn:v3Api.listSubjects});
  const rows=(docs.data?.items??[]).filter(d=>(!state||state===d.parse_status)&&d.file_name.toLocaleLowerCase().includes(term.toLocaleLowerCase()));
  const stats=[
    ['Người dùng hoạt động',users.data?.items.filter(u=>u.is_active).length,'/quan-ly-nguoi-dung',faUserGroup],
    ['Câu hỏi ngân hàng',questions.data?.items.filter(q=>q.lifecycle_status==='COMPLETE').length,'/quan-ly',faClipboard],
    ['Tài liệu',docs.data?.items.length,'/quan-ly-tai-lieu',faBook],
    ['Hàng đợi cần xử lý',jobs.data?.items.filter(j=>['FAILED','DEAD_LETTER'].includes(j.status)).length,'/quan-ly-job',faList],
    ['Học phần',subjects.data?.items.length,'/danh-muc',faChartBar],
  ] as const;
  return <main className="admin-overview-page">
    <section className="overview-header"><div><span>Quản trị hệ thống</span><h1>Tổng quan vận hành</h1>
      <p>Theo dõi sức khỏe hệ thống, hàng đợi kiểm duyệt và hoạt động của các học phần.</p></div>
      <button className="overview-primary-button" onClick={()=>void qc.invalidateQueries()}>Làm mới</button></section>
    <section className="overview-stats">{stats.map(([label,n,path,icon])=>
      <Link key={path} to={path} className={'overview-stat '+(path==='/quan-ly-job'?'overview-stat--jobs':'')}>
        <FontAwesomeIcon icon={icon}/><div><span>{label}</span><b>{n??'—'}</b></div></Link>)}</section>
    <section className="overview-grid">
      <section className="overview-panel overview-panel--wide"><div className="overview-panel-heading">
        <div><span>Tài liệu toàn hệ thống · Chỉ đọc</span><h2>Giám sát tài liệu</h2></div><Link to="/quan-ly-tai-lieu">Xem kho tài liệu</Link></div>
        <form className="overview-document-filters" onSubmit={e=>e.preventDefault()}>
          <label>Tìm tài liệu<input type="search" placeholder="Tìm tên tài liệu hoặc tên file..." value={term} onChange={e=>setTerm(e.target.value)}/></label>
          <label>Trạng thái<select value={state} onChange={e=>setState(e.target.value)}><option value="">Tất cả</option>
            {[...new Set(docs.data?.items.map(d=>d.parse_status))].map(k=><option key={k}>{k}</option>)}</select></label>
          <button type="reset" className="overview-primary-button" onClick={()=>{setTerm('');setState('');}}>Xóa lọc</button>
        </form><div className="overview-table-wrap" role="region" aria-label="Bảng tài liệu" tabIndex={0}><table className="overview-table">
          <thead><tr><th>Tài liệu</th><th>Học phần</th><th>Trạng thái</th><th>Xử lý</th><th>Cập nhật</th></tr></thead>
          <tbody>{rows.map(d=><tr key={d.document_version_id}><td>{d.file_name}</td>
            <td>{subjects.data?.items.find(s=>s.id===d.subject_id)?.name}</td><td>{d.is_revoked?'Đã thu hồi':d.parse_status}</td>
            <td>{d.parser_engine}</td><td>{new Date(d.created_at).toLocaleDateString('vi-VN')}</td></tr>)}</tbody></table></div>
        {!rows.length&&<p className="overview-empty">{docs.isError?'Không tải được tài liệu.':'Không có tài liệu phù hợp.'}</p>}
      </section>
      <section className="overview-panel"><h2>Cấu hình hệ thống</h2>
        {['api_prefix','generator_model','evaluator_model','embedding_model','reranker_model'].map(k=>
          <p key={k}>{k} <b>{String(sys.data?.[k]??'—')}</b></p>)}
      </section>
      <section className="overview-panel"><h2>Hàng đợi</h2>
        {jobs.data?.items.slice(0,8).map(j=><p key={j.job_id}>{j.job_type} · {j.status}</p>)}
        <Link to="/quan-ly-job">Xem tất cả</Link>
      </section>
    </section>
  </main>;
}