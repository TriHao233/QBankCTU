import {useState} from 'react';
import {FontAwesomeIcon as Icon} from '@fortawesome/react-fontawesome';
import {faCircleCheck,faUserGroup,faUser,faFileLines,faShieldHalved,faEnvelope,faPen,faLock,faBriefcase} from '@fortawesome/free-solid-svg-icons';
import {Link} from 'react-router-dom';
import {useQuery} from '@tanstack/react-query';
import {useAuth} from '../AuthContext';
import {v3Api} from '../api';
import {AdminWorkspace,MoodlePage} from './AdminWorkspace';
import {QuestionWorkspace} from './QuestionWorkspace';
import {ContactPage} from './ContactPage';
import {DashboardPage} from './DashboardPage';
import '../css/SubjectManage.css';
import '../css/UserProfile.css';
import '../css/TaskCalendarPage.css';

function Profile(){
  const {user}=useAuth();
  const [security,setSecurity]=useState(false);
  const role=user?.role==='ADMIN'?'Quản trị viên':'Giảng viên';
  const [requesting,setRequesting]=useState(false);
  const [desired,setDesired]=useState('');
  const joined=user?.created_at?new Date(user.created_at).toLocaleDateString('vi-VN'):'—';
  const memberships=Object.entries(user?.subject_memberships??{});
  return <main className="profile-page">
    <section className="page-hero"><div className="container"><div className="profile-hero-row">
      <div className="profile-avatar-wrap"><span className="profile-avatar initials">{user?.full_name.slice(0,1)}</span></div>
      <div className="profile-hero-text"><span className="profile-role-badge">{role}</span>
        <h1 className="page-hero-title">{user?.full_name}</h1><p className="page-hero-desc"><Icon icon={faEnvelope}/> {user?.email}</p></div>
      <button className="btn profile-edit-button" aria-pressed={requesting} onClick={()=>{
        setSecurity(false);setDesired(user?.full_name??'');setRequesting(!requesting);
      }}><Icon icon={faPen}/> {requesting?'Hủy yêu cầu':'Yêu cầu chỉnh sửa'}</button>
    </div></div></section>
    <section className="profile-body"><div className="container profile-grid"><div className="profile-main">
      <div className="profile-tabs">{['Thông tin cá nhân','Bảo mật'].map((t,i)=>
        <button key={t} className={security===Boolean(i)?'profile-tab profile-tab--active':'profile-tab'} aria-pressed={security===Boolean(i)} onClick={()=>{setRequesting(false);setSecurity(!!i);}}>
          <Icon icon={i?faLock:faUser}/> {t}</button>)}</div>
      <div className="card profile-card">
        <div className="profile-card-heading"><span className="profile-section-icon"><Icon icon={security?faLock:faUser}/></span>
          <div><h2 className="profile-card-title">{security?'Bảo mật':'Thông tin cá nhân'}</h2>
          <p>{security?'Xác thực qua cổng đăng nhập của trường.':'Kiểm tra thông tin trong hồ sơ của bạn.'}</p></div></div>
        {security?<p>Liên hệ đơn vị quản lý danh tính để đổi mật khẩu. Không gửi mật khẩu qua email.</p>:<>
          <div className="profile-form-section profile-form-section--avatar">
            <h4><Icon icon={faUser}/> Ảnh đại diện</h4>
            <div className="field-group"><div className="avatar-edit-row">
              <span className="avatar-preview initials">{user?.full_name.slice(0,1)}</span>
              <span className="field-hint">Ảnh đại diện do cổng xác thực quản lý.</span>
            </div></div>
          </div>
          <div className="profile-form-section"><h4><Icon icon={faUser}/> Thông tin cơ bản</h4>
            <label className="field-group"><span className="field-label">Họ và tên</span>
              <input className="field-input" value={requesting?desired:user?.full_name??''} readOnly={!requesting}
                maxLength={120} onChange={e=>setDesired(e.target.value)}/></label>
            <div className="field-row-2">{[['Email',user?.email,'Dùng để đăng nhập.'],['Vai trò',role,'Chỉ quản trị viên mới thay đổi được vai trò.']].map(([label,v,hint])=>
              <label className="field-group" key={label}><span className="field-label">{label}</span>
                <input className="field-input" value={v??''} readOnly/><span className="field-hint">{hint}</span></label>)}</div>
            {requesting&&<div className="qb-row"><p>Soạn email và chọn quản trị viên của đơn vị làm người nhận. Thông tin chỉ thay đổi sau khi được cập nhật trên hệ thống.</p>
              {desired.trim()&&desired.trim()!==user?.full_name&&<a className="btn btn--primary"
                href={'mailto:?subject=QBankCTU&body='+encodeURIComponent('Đề nghị cập nhật họ và tên thành '+desired.trim())}>Soạn email yêu cầu</a>}</div>}
          </div>
          <div className="profile-form-section"><h4><Icon icon={faBriefcase}/> Thông tin công tác</h4>
            <label className="field-group"><span className="field-label">Mã số cán bộ (MSCB)</span>
              <input className="field-input" value={user?.staff_code||'—'} readOnly/></label>
          </div>
        </>}
      </div></div>
      <aside className="profile-side"><div className="card side-card">
        <h3><Icon icon={faCircleCheck}/> Trạng thái tài khoản</h3>
        <div className="status-row"><span className="status-dot"/>Đang hoạt động</div>
        <ul className="info-list">
          <li><span className="info-list-label"><Icon icon={faUserGroup}/> Vai trò</span><span>{role}</span></li>
          <li><span className="info-list-label"><Icon icon={faFileLines}/> Ngày tham gia</span><span>{joined}</span></li>
        </ul></div>
        <div className="card side-card"><h3><Icon icon={faShieldHalved}/> Quyền đang có</h3>
          <ul className="profile-permission-list">
            {user?.role==='ADMIN'&&<li>Quản trị hệ thống</li>}
            {memberships.map(([id,r])=><li key={id}>{r==='PHU_TRACH'?'Phụ trách':'Tham gia'} · {id}</li>)}
          </ul>
          {!memberships.length&&user?.role==='TEACHER'&&<p>Chưa được phân công học phần.</p>}
        </div></aside>
    </div></section>
  </main>;
}

function Subjects(){
  const [term,setTerm]=useState('');
  const [selected,setSelected]=useState('');
  const [filter,setFilter]=useState('');
  const subjects=useQuery({queryKey:['v3-subjects'],queryFn:v3Api.listSubjects});
  const clos=useQuery({queryKey:['v3-clos',selected],queryFn:()=>v3Api.listSubjectClos(selected),enabled:!!selected});
  const members=useQuery({queryKey:['v3-members',selected],queryFn:()=>v3Api.listSubjectMembers(selected),enabled:!!selected});
  const rows=subjects.data?.items??[];
  const visible=rows.filter(s=>(!filter||filter===s.member_role)&&(s.code+' '+s.name).toLocaleLowerCase().includes(term.toLocaleLowerCase()));
  const current=rows.find(s=>s.id===selected);
  return <main className="subject-manage-page"><section className="subject-workspace"><div className="container">
    <div className="subject-topbar"><div><h1>Quản lý học phần</h1>
      <p>Xem học phần bạn phụ trách hoặc tham gia, chuẩn đầu ra và thành viên.</p></div>
      <div className="subject-topbar-actions"><button className="btn btn--outline" onClick={()=>void subjects.refetch()}>Làm mới</button>
        <Link to="/lien-he?tab=subject" className="btn btn--primary">Đề xuất học phần</Link></div></div>
    <div className="subject-stat-grid">{[['Tổng học phần',''],['Bạn phụ trách','PHU_TRACH'],['Tham gia','THAM_GIA']].map(([label,r])=>
      <button key={label} className="subject-stat" onClick={()=>setFilter(r)}><b>{rows.filter(s=>!r||s.member_role===r).length}</b><span>{label}</span></button>)}</div>
    <div className="subject-shell"><aside className="subject-sidebar">
      <div className="subject-sidebar-head"><input className="field-input subject-search" aria-label="Tìm học phần" placeholder="Tìm mã, tên học phần..." value={term} onChange={e=>setTerm(e.target.value)}/>
        <div className="subject-segments">{[['Phụ trách','PHU_TRACH'],['Tham gia','THAM_GIA'],['Tất cả','']].map(([label,key])=>
          <button key={label} aria-pressed={filter===key} className={filter===key?'is-active':''} onClick={()=>setFilter(key)}>{label}</button>)}</div></div>
      {!visible.length&&<p className="empty-note">{subjects.isError?'Không tải được học phần.':'Chưa có học phần trong bộ lọc này.'}</p>}
      <div className="subject-list">{visible.map(s=><button key={s.id} className={'subject-row'+(s.id===selected?' active':'')} onClick={()=>setSelected(s.id)}>
        <span className="subject-row-code">{s.code}</span><span className="subject-row-main">{s.name}</span></button>)}</div></aside>
      <section className="subject-panel">{!current?<div className="subject-placeholder"><h2>Chọn một học phần</h2><p>Chi tiết học phần, chuẩn đầu ra và thành viên sẽ hiển thị tại đây.</p></div>:<>
        <header className="subject-detail-header"><span className="subject-code-pill">{current.code}</span><h2>{current.name}</h2></header>
        <div className="subject-detail-grid"><section className="detail-block"><h3>Chuẩn đầu ra</h3>
          {clos.data?.items.map(c=><p key={c.id}>{c.code} · {c.description} (Bloom {c.bloom_target_min}–{c.bloom_target_max})</p>)}</section>
          <section className="detail-block"><h3>Thành viên</h3>
            {members.data?.items.map(m=><p key={m.user_id}>{m.full_name} · {m.member_role}</p>)}</section>
        </div>{(clos.isError||members.isError)&&<p role="alert">Không thể tải chi tiết học phần.</p>}
      </>}</section>
    </div></div></section></main>;
}

type Task={id:string;title:string;date:string;done:boolean};
function readTasks(key:string):Task[]{
  try {
    const data:unknown=JSON.parse(localStorage.getItem(key)??'[]');
    return Array.isArray(data)?data.filter(t=>t&&typeof t.id==='string'&&typeof t.title==='string'&&typeof t.date==='string'&&typeof t.done==='boolean'):[];
  } catch {return [];}
}
function Calendar({identity}:{identity:string}){
  const key='calendar.v3.'+identity;
  const [own,setOwn]=useState(()=>readTasks(key));
  const [view,setView]=useState(0);
  const [form,setForm]=useState(false);
  const [notice,setNotice]=useState('');
  const [date,setDate]=useState(()=>new Date().toLocaleDateString('sv-SE'));
  const [category,setCategory]=useState('');
  const [status,setStatus]=useState('');
  const jobs=useQuery({queryKey:['v3-jobs'],queryFn:v3Api.listJobs});
  const today=new Date().toLocaleDateString('sv-SE');
  const start=new Date(date+'T00:00:00');
  start.setDate(start.getDate()-(start.getDay()+6)%7);
  const end=new Date(start);end.setDate(start.getDate()+7);
  const pending=own.filter(t=>!t.done);
  const tasks=[...own.map(t=>({...t,source:'Cá nhân'})),...(jobs.data?.items??[]).map(j=>({
    id:j.job_id,title:j.job_type+' · '+j.status,source:'Hệ thống',date:new Date(j.created_at).toLocaleDateString('sv-SE'),done:['SUCCEEDED','COMPLETED'].includes(j.status)
  }))].filter(t=>(!category||t.source===category)&&(!status||t.done===(status==='done'))&&
    (!view||(view===1?t.date>=start.toLocaleDateString('sv-SE')&&t.date<end.toLocaleDateString('sv-SE'):t.date.slice(0,7)===date.slice(0,7))))
    .sort((a,b)=>a.date.localeCompare(b.date));
  function save(items:Task[]){
    try{localStorage.setItem(key,JSON.stringify(items));setOwn(items);setForm(false);setNotice('');}
    catch{setNotice('Không thể lưu vào trình duyệt.');}
  }
  return <main className="task-calendar-page"><section className="page-hero"><div className="container">
    <h1 className="page-hero-title">Lịch công việc</h1><p className="page-hero-desc">Theo dõi tài liệu, câu hỏi và việc cần làm trong hệ thống — không phải lịch cá nhân ngoài dự án.</p>
    <div className="calendar-tabs">{['Danh sách','Tuần','Tháng'].map((label,i)=>
      <button key={label} aria-pressed={view===i} className={view===i?'calendar-tab calendar-tab--active':'calendar-tab'} onClick={()=>setView(i)}>{label}</button>)}</div>
  </div></section><section className="calendar-body"><div className="container"><div className="calendar-grid">
    <div className="calendar-main card"><div className="list-card-header"><h2>Danh sách việc</h2>
      <div className="list-toolbar"><select className="field-select" aria-label="Trạng thái" value={status} onChange={e=>setStatus(e.target.value)}><option value="">Tất cả trạng thái</option><option value="open">Chưa xong</option><option value="done">Hoàn thành</option></select>
        <select className="field-select" aria-label="Nguồn" value={category} onChange={e=>setCategory(e.target.value)}><option value="">Tất cả nguồn</option><option>Cá nhân</option><option>Hệ thống</option></select></div></div>
      {!!view&&<label>Ngày trong {view===1?'tuần':'tháng'} <input type="date" value={date} onChange={e=>setDate(e.target.value||today)}/></label>}
      {!tasks.length&&<p className="empty-note">{jobs.isError?'Không thể tải công việc hệ thống.':'Không có việc nào phù hợp bộ lọc.'}</p>}
      {tasks.map(t=><div className="qb-row" key={t.id}><span>{t.date} · {t.title}</span>
        {t.source==='Cá nhân'&&<><label><input type="checkbox" checked={t.done} onChange={()=>save(own.map(o=>o.id===t.id?{...o,done:!o.done}:o))}/> Hoàn thành</label>
          <button className="btn btn--outline" onClick={()=>save(own.filter(o=>o.id!==t.id))}>Xóa</button></>}</div>)}
    </div>
    <aside className="calendar-side"><div className="card side-card">
      <button className="btn btn--primary" onClick={()=>setForm(!form)}>{form?'Đóng':'+ Tạo việc mới'}</button>
      {form&&<form className="qb-form" onSubmit={e=>{e.preventDefault();const d=new FormData(e.currentTarget);
        save([...own,{id:crypto.randomUUID(),title:String(d.get('title')),date:String(d.get('date')),done:false}]);}}>
        <p>Việc cá nhân chỉ lưu trong trình duyệt này. Tránh nhập nội dung đề thi.</p>
        <label>Tên việc<input name="title" required maxLength={140}/></label><label>Hạn<input type="date" name="date" required defaultValue={date}/></label>
        <button className="btn btn--primary">Lưu</button></form>}
      {notice&&<p role="alert">{notice}</p>}</div>
      {['Sắp đến hạn','Quá hạn'].map((label,i)=><div className="card side-card" key={label}><h3>{label}</h3>
        {pending.filter(t=>i?t.date<today:t.date>=today).map(t=><p key={t.id}>{t.date} · {t.title}</p>)}
        {!pending.some(t=>i?t.date<today:t.date>=today)&&<p>Không có việc {label.toLocaleLowerCase()}.</p>}</div>)}
    </aside>
  </div></div></section></main>;
}

export function WorkspacePage({screen}:{screen:string}){
  const {user}=useAuth();
  switch(screen){
    case 'lien-he': return <ContactPage/>;
    case 'ho-so':return <Profile/>;
    case 'tong-quan':return <DashboardPage/>;
    case 'lich-cong-viec':return user?<Calendar key={user.user_id} identity={user.user_id}/>:null;
    case 'quan-ly-hoc-phan':return <Subjects/>;
    case 'quan-ly-nguoi-dung':case 'quan-ly-job':case 'nhat-ky-he-thong':return <AdminWorkspace screen={screen}/>;
    case 'quan-ly-moodle':return <MoodlePage/>;
    case 'tong-ket':case 'duyet-ai':case 'quan-ly':return <QuestionWorkspace screen={screen}/>;
    default:return <p role="alert">Không tìm thấy trang.</p>;
  }
}
