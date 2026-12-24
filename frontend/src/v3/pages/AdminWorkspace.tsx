import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {FontAwesomeIcon as Icon} from '@fortawesome/react-fontawesome';
import {faRotateRight,faFileCsv,faFileExcel,faSearch,faFilter,faEnvelope,faUserGroup,faClockRotateLeft,faChevronLeft,faChevronRight} from '@fortawesome/free-solid-svg-icons';
import {downloadRows} from '../adminExport';
import {Link} from 'react-router-dom';
import {v3Api} from '../api';
import '../css/AdminJobsPage.css';
import '../css/UsersAdminPage.css';
import '../css/AdminMoodlePage.css';

const labels={
 'quan-ly-nguoi-dung':['Quản lý người dùng','Quản lý tài khoản giảng viên và quản trị viên. Phân công phụ trách/tham gia học phần thực hiện tại Danh mục học phần.'],
 'nhat-ky-he-thong':['Nhật ký hệ thống','Theo dõi hành động nhạy cảm, thay đổi quyền và luồng xử lý trên toàn hệ thống.'],
 'quan-ly-job':['Hàng đợi hệ thống','Theo dõi hàng đợi sinh câu hỏi, đánh giá chất lượng và xử lý tài liệu.'],
};
export function AdminWorkspace({screen}:{screen:keyof typeof labels}){
  const users=screen==='quan-ly-nguoi-dung', audit=screen==='nhat-ky-he-thong', jobs=screen==='quan-ly-job';
  const accounts=useQuery({queryKey:['v3-users'],queryFn:v3Api.listUsers,enabled:users});
  const logs=useQuery({queryKey:['v3-audit'],queryFn:v3Api.listAuditLogs,enabled:audit});
  const queue=useQuery({queryKey:['v3-jobs'],queryFn:v3Api.listJobs,enabled:jobs,refetchInterval:5000});
  const data=users?accounts:audit?logs:queue;
  const [term,setTerm]=useState('');
  const [kind,setKind]=useState('');
  const [from,setFrom]=useState('');
  const [until,setUntil]=useState('');
  const [selected,setSelected]=useState('');
  const [notice,setNotice]=useState('');
  const [who,setWho]=useState('');
  const [type,setType]=useState('');
  const [target,setTarget]=useState('');
  const [overdue,setOverdue]=useState(false);
  const [page,setPage]=useState(1);
  const fields=users?['Người dùng','Vai trò','MSCB','Trạng thái','Ngày tạo']:audit?['Thời gian','Hành động','Người thực hiện','Đối tượng']:['Loại','Trạng thái','Đối tượng','Người tạo','Lần thử','Thời gian','Lỗi'];
  const rows=users?(accounts.data?.items??[]).map(u=>({
      id:u.id,key:u.role,date:u.created_at,who:'',type:'',target:'',expired:false,
      cells:[u.full_name+' · '+u.email,u.role,u.staff_code,u.is_active?'Hoạt động':'Đã khóa',new Date(u.created_at).toLocaleDateString('vi-VN')]})):
    audit?(logs.data?.items??[]).map(a=>({
      id:String(a.id),key:a.action,date:a.created_at,who:a.actor_user_id||a.actor_role,type:a.resource_type,target:a.resource_id,expired:false,
      cells:[new Date(a.created_at).toLocaleString('vi-VN'),a.action,a.actor_user_id||a.actor_role,a.resource_type+' '+a.resource_id]})):
    (queue.data?.items??[]).map(j=>({
      id:j.job_id,key:j.status,date:j.created_at,who:j.requested_by_user_id||'',type:j.job_type,target:j.subject_id||'',
      expired:j.status==='RUNNING'&&!!j.lease_expires_at&&Date.parse(j.lease_expires_at)<Date.now(),
      cells:[j.job_type,j.status,j.subject_id,j.requested_by_user_id||'—',String(j.attempt_count),new Date(j.created_at).toLocaleString('vi-VN'),j.error_message]}));
  const filtered=rows.filter(r=>{
    const date=new Date(r.date).toLocaleDateString('sv-SE');
    return (!kind||kind===r.key)&&(!from||date>=from)&&(!until||date<=until)
      &&(!overdue||r.expired)&&(!who||r.who===who)&&(!type||r.type===type)&&(!target||r.target.includes(target))
      &&[r.id,...r.cells].join(' ').toLocaleLowerCase().includes(term.toLocaleLowerCase());
  });
  const pages=Math.max(1,Math.ceil(filtered.length/10));
  const current=Math.min(page,pages);
  const chosen=filtered.find(r=>r.id===selected);
  const summary=users?[['Tổng tài khoản',''],['Quản trị viên','ADMIN'],['Giảng viên','TEACHER']]:
    [['Tổng tác vụ',''],['Đang chạy','RUNNING'],['Cần xử lý','FAILED']];
  function selectFilter(title:string,key:'key'|'type'|'who',value:string,change:(v:string)=>void){
    return <div className="toolbar-field"><label htmlFor={key}><Icon icon={faFilter}/>{title}</label>
      <select id={key} value={value} onChange={e=>change(e.target.value)}><option value="">Tất cả {title.toLowerCase()}</option>
        {[...new Set([...rows.map(r=>r[key]),value])].filter(Boolean).map(k=><option key={k}>{k}</option>)}</select></div>;
  }
  function reset(){
    setTerm('');setKind('');setType('');setWho('');setTarget('');setOverdue(false);setFrom('');setUntil('');setPage(1);
  }
  async function cancel(){
    try {await v3Api.cancelJob(selected);await queue.refetch();setNotice('Đã gửi yêu cầu hủy tác vụ.');}
    catch(e){setNotice(e instanceof Error?e.message:'Không thể hủy.');}
  }
  return <main className={'admin-jobs-page'+(users?' users-page':'')}>
    <section className="jobs-header"><div><span>{users?'Khu vực quản trị':'Quản trị hệ thống'}</span>
      <h1>{labels[screen][0]}</h1><p>{labels[screen][1]}</p></div>
      <div className="jobs-header-actions">
        {!users&&(['csv','xlsx'] as const).map(format=><button key={format} className="jobs-secondary-button" disabled={!filtered.length}
          onClick={()=>downloadRows(screen,format,[['ID',...fields],...filtered.map(r=>[r.id,...r.cells])])}>
          <Icon icon={format==='csv'?faFileCsv:faFileExcel}/>Xuất {format.toUpperCase()}</button>)}
        <button className={users?'jobs-secondary-button':'jobs-primary-button'} onClick={()=>void data.refetch()}><Icon icon={faRotateRight}/>Làm mới</button>
        {users&&<Link className="jobs-secondary-button" to="/nhat-ky-he-thong"><Icon icon={faClockRotateLeft}/>Nhật ký hệ thống</Link>}
        {users&&<Link className="jobs-secondary-button" to="/dang-ky"><Icon icon={faEnvelope}/>Yêu cầu tài khoản</Link>}
        {users&&<Link className="jobs-primary-button" to="/danh-muc"><Icon icon={faUserGroup}/>Phân công học phần</Link>}
      </div>
    </section>
    {!audit&&<section className={users?'jobs-summary users-summary':'jobs-summary'}>
      {summary.map(([label,value],i)=><button key={label} className={'summary-tile '+(users?'':['','summary-tile--active','summary-tile--danger'][i])}
        aria-pressed={value===kind&&!overdue} onClick={()=>{reset();setKind(value);}}>
        <b>{rows.filter(r=>!value||value===r.key).length}</b><span>{label}</span></button>)}
      {users?<button className="summary-tile" onClick={()=>{reset();setTerm('Đã khóa');}}><b>{accounts.data?.items.filter(u=>!u.is_active).length??0}</b><span>Đã khóa</span></button>:
        <button className="summary-tile summary-tile--warning" title="Tác vụ đang chạy nhưng đã hết hạn thuê" onClick={()=>{reset();setOverdue(true);}}><b>{rows.filter(r=>r.expired).length}</b><span>Quá lâu</span></button>}
    </section>}
    <section onChange={()=>setPage(1)} className={users?'jobs-toolbar jobs-toolbar--users':audit?'jobs-toolbar jobs-toolbar--audit':'jobs-toolbar'}>
      <div className="toolbar-field toolbar-field--search"><label htmlFor="admin-search"><Icon icon={faSearch}/>Tìm kiếm</label>
        <input id="admin-search" type="search" placeholder={users?'Tên, tài khoản, email...':jobs?'Mã tác vụ, đối tượng, lỗi...':'Hành động, người thực hiện, đối tượng...'} value={term} onChange={e=>setTerm(e.target.value)}/></div>
      {jobs&&selectFilter('Loại','type',type,setType)}
      {selectFilter(fields[1],'key',kind,setKind)}
      {audit&&selectFilter('Đối tượng','type',type,setType)}
      {!users&&<>{selectFilter(jobs?'Người tạo':'Người thực hiện','who',who,setWho)}
        {audit&&<div className="toolbar-field"><label htmlFor="resource">Mã đối tượng</label><input id="resource" value={target} onChange={e=>setTarget(e.target.value)}/></div>}
        <div className="toolbar-field"><label htmlFor="from">Từ ngày</label><input id="from" type="date" value={from} onChange={e=>setFrom(e.target.value)}/></div>
        <div className="toolbar-field"><label htmlFor="until">Đến ngày</label><input id="until" type="date" value={until} onChange={e=>setUntil(e.target.value)}/></div></>}
      {jobs&&<label className="jobs-toggle"><input type="checkbox" checked={overdue} onChange={e=>setOverdue(e.target.checked)}/>Chỉ tác vụ quá lâu</label>}
    </section>
    <section className="jobs-layout"><div className="jobs-table-panel"><div className="jobs-table-header">
      <div><h2>{users?'Danh sách người dùng':audit?'Nhật ký':'Danh sách tác vụ'}</h2><span>{filtered.length} kết quả{users?'':audit?' trong 100 nhật ký gần nhất':' trong 50 tác vụ gần nhất'}</span></div></div>
      <div className="jobs-table-wrap" tabIndex={0} role="region" aria-label={labels[screen][0]}><table className={users?'jobs-table users-table':'jobs-table'}><thead><tr>{fields.map(k=><th key={k}>{k}</th>)}</tr></thead>
        <tbody>{filtered.slice((current-1)*10,current*10).map(row=><tr key={row.id} className={selected===row.id?'is-selected':''}>
          {row.cells.map((c,i)=><td key={i}>{i?c??'—':<button onClick={()=>{setSelected(row.id===selected?'':row.id);setNotice('');}}>{c}</button>}</td>)}</tr>)}</tbody></table></div>
      {data.isError?<p role="alert">Không thể tải dữ liệu.</p>:!filtered.length&&<p className="jobs-empty">{data.isPending?'Đang tải...':users&&!rows.length?'Chưa có người dùng nào trong hệ thống.':audit?'Không có nhật ký phù hợp với bộ lọc hiện tại.':'Không có tác vụ phù hợp với bộ lọc hiện tại.'}</p>}
      <div className="jobs-pagination">
        <button aria-label="Trang trước" disabled={current<=1} onClick={()=>setPage(current-1)}><Icon icon={faChevronLeft}/></button>
        <span>Trang {current} / {pages}</span>
        <button aria-label="Trang sau" disabled={current>=pages} onClick={()=>setPage(current+1)}><Icon icon={faChevronRight}/></button>
      </div>
    </div>
    {(!users||chosen)&&<aside className="job-detail-panel">
      {!chosen?<p className="jobs-empty">Chọn {audit?'một nhật ký':'một tác vụ'} để xem chi tiết.</p>:<>
        <h2>{chosen.id}</h2>{chosen.cells.map((c,i)=><p key={i}><strong>{fields[i]} </strong>{c||'—'}</p>)}
        {jobs&&['RUNNING','QUEUED','RETRYING'].includes(chosen.key)&&<button className="jobs-secondary-button" onClick={()=>void cancel()}>Hủy tác vụ</button>}
        {notice&&<p role="status">{notice}</p>}
      </>}</aside>}</section>
  </main>;
}

export function MoodlePage(){
  const exams=useQuery({queryKey:['v3-exams','all'],queryFn:()=>v3Api.listExams()});
  const [selected,setSelected]=useState('');
  const [subject,setSubject]=useState('');
  const [format,setFormat]=useState('Moodle XML');
  const items=exams.data?.items??[];
  const list=items.filter(ex=>!subject||ex.subject_id===subject);
  const active=list.find(ex=>ex.exam_id===selected);
  const totalVariants=items.reduce((sum,ex)=>sum+ex.variant_codes.length,0);
  const counts=[
    ['Tổng số đề',items.length],
    ['Học phần đã có đề thi',new Set(items.map(ex=>ex.subject_id)).size],
    ['Tổng số mã đề',totalVariants],
    ['Đề nhiều mã',items.filter(ex=>ex.variant_codes.length>1).length],
  ] as const;
  const [multiple,setMultiple]=useState(false);
  const visible=list.filter(ex=>!multiple||ex.variant_codes.length>1);
  return <main className="admin-moodle-page"><section className="moodle-header"><div><span>Quản trị hệ thống</span>
    <h1>Kết nối Moodle</h1><p>Chọn học phần và đề thi để xem hướng dẫn trao đổi qua tệp Moodle XML hoặc GIFT. Giảng viên xuất tệp tại trang đề thi.</p></div>
    <button className="moodle-primary-button" onClick={()=>void exams.refetch()}><Icon icon={faRotateRight}/> Làm mới</button></section>
    <section className="moodle-summary">
      {counts.map(([label,value],index)=><button type="button" key={label}
        aria-pressed={index===3?multiple:index===0&&!subject&&!multiple}
        onClick={()=>{
          setSelected('');setSubject('');setMultiple(index===3);
          if(index===1)document.getElementById('moodle-subject')?.focus();
          if(index===2)document.getElementById('moodle-exam')?.focus();
        }}><b>{exams.data?value:'—'}</b><span>{label}</span></button>)}
    </section>
    <section className="moodle-layout">
      <div className="moodle-target-panel">
        <div className="panel-heading"><div><h2>Danh sách đề thi</h2><span>{visible.length} đề</span></div>
          <Link className="moodle-primary-button" to="/lam-de-thi">Xem tất cả đề</Link></div>
        {exams.isError?<p role="alert">Không thể tải đề thi.</p>:exams.isPending?<p role="status">Đang tải…</p>:
          !visible.length?<p className="moodle-empty">Chưa có đề thi phù hợp.</p>:
          <div className="target-list">{visible.map(ex=>
            <button className={'target-row'+(ex.exam_id===selected?' target-row--active':'')} key={ex.exam_id}
              onClick={()=>setSelected(ex.exam_id)}>{ex.title} · {ex.variant_codes.length} mã đề</button>)}</div>}
      </div>
      <div className="moodle-form-panel">
        <div className="panel-heading"><div><h2>Thông tin trao đổi</h2>
          <span>Giảng viên có quyền xuất tệp tại trang đề thi. Quản trị viên chỉ xem thông tin chung.</span></div></div>
        <div className="qb-form">
          <label>Học phần<select id="moodle-subject" value={subject} onChange={e=>{setSubject(e.target.value);setSelected('');}}>
            <option value="">Tất cả học phần</option>
            {[...new Set(items.map(ex=>ex.subject_id))].map(id=><option key={id}>{id}</option>)}
          </select></label>
          <label>Đề thi<select value={selected} id="moodle-exam" onChange={e=>setSelected(e.target.value)}>
            <option value="">Chọn đề thi</option>
            {visible.map(ex=><option value={ex.exam_id} key={ex.exam_id}>{ex.title}</option>)}
          </select></label>
          {active&&<p>Mã đề {active.variant_codes.join(', ')} · {active.status}</p>}
          <label>Định dạng<select value={format} onChange={e=>setFormat(e.target.value)}>
            <option>Moodle XML</option><option>GIFT</option>
          </select></label>
          <p role="status">Chọn {format} khi nhập câu hỏi vào Moodle. Hệ thống sẽ từ chối xuất nếu không bảo toàn được cách chấm điểm.</p>
        </div>
      </div>
    </section>
  </main>;
}
