import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {FontAwesomeIcon as Icon} from '@fortawesome/react-fontawesome';
import {faRotateRight,faFileExcel,faChevronDown,faFilter,faUpload,faHourglassHalf,faRotate} from '@fortawesome/free-solid-svg-icons';
import {downloadRows} from '../adminExport';
import {Link} from 'react-router-dom';
import {v3Api, type QuestionListItem} from '../api';
import {useAuth} from '../AuthContext';
import '../css/ManagePage.css';
import '../css/QuestionSummaryPage.css';
import '../css/AdminAiReviewPage.css';

interface Summary {title:string;note?:string;columns:string[];rows:(string|number)[][]}
function SummaryTable({title,note,columns,rows}:Summary) {
  return <section className="jobs-table-panel summary-panel"><div className="jobs-table-header"><div><h2>{title}</h2>{note&&<span>{note}</span>}</div></div>
    <div className="jobs-table-wrap"><table className="jobs-table summary-table">
      <thead><tr>{columns.map(c=><th key={c}>{c}</th>)}</tr></thead>
      <tbody>{rows.map(([key,...values],index)=><tr key={index}><th scope="row">{key}</th>{values.map((v,i)=><td key={i}>{v}</td>)}</tr>)}</tbody>
    </table></div></section>;
}

export function QuestionWorkspace({screen}:{screen:string}) {
  const {user}=useAuth();
  const [term,setTerm]=useState('');
  const [filtersOpen,setFiltersOpen]=useState(false);
  const [exchangeOpen,setExchangeOpen]=useState(false);
  const [coverageOpen,setCoverageOpen]=useState(false);
  const [language,setLanguage]=useState('');
  const [type,setType]=useState('');
  const [subject,setSubject]=useState('');
  const [stage,setStage]=useState('');
  const [from,setFrom]=useState('');
  const [until,setUntil]=useState('');
  const [active,setActive]=useState('');
  const [notice,setNotice]=useState('');
  const listing=useQuery({queryKey:['v3-questions'],queryFn:()=>v3Api.listQuestions()});
  const subjects=useQuery({queryKey:['v3-subjects'],queryFn:v3Api.listSubjects});
  const documents=useQuery({queryKey:['v3-documents','all'],queryFn:()=>v3Api.listDocuments(),enabled:screen==='quan-ly'});
  const detail=useQuery({queryKey:['v3-question-detail',active],queryFn:()=>v3Api.getQuestionDetail(active),enabled:!!active});
  const all=(listing.data?.items??[]).filter(q=>(!subject||q.subject_id===subject)
    &&(!from||new Date(q.created_at).toLocaleDateString('sv-SE')>=from)&&(!until||new Date(q.created_at).toLocaleDateString('sv-SE')<=until));
  const visible=all.filter(q=>(!language||q.language===language)&&(!type||q.question_type===type)&&(!stage||q.lifecycle_status===stage)&&(q.stem+' '+q.question_id).toLocaleLowerCase().includes(term.toLocaleLowerCase()));
  const selector=<select id="summary-subject" aria-label="Học phần" className="field-select" value={subject} onChange={e=>setSubject(e.target.value)}>
    <option value="">Các học phần của tôi</option>{subjects.data?.items.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}
  </select>;
  const search=<input type="search" aria-label="Tìm câu hỏi" className="field-input search-input" value={term}
    placeholder="Tìm câu hỏi theo nội dung hoặc mã..." onChange={e=>setTerm(e.target.value)}/>;
  const num=(key:string)=>all.filter(q=>!key||q.lifecycle_status===key).length;
  const refresh=()=>void listing.refetch();
  const feedback=listing.isError?<p role="alert">Không tải được câu hỏi.</p>:listing.isPending?<p role="status">Đang tải...</p>:null;
  if(screen==='tong-ket') {
    const group=(key:(q:QuestionListItem)=>string,counts:(items:QuestionListItem[])=>number[])=>
      [...new Set(all.map(key))].map(id=>[id,...counts(all.filter(q=>key(q)===id))]);
    const clo=(q:QuestionListItem)=>q.clo_id||'Chưa gán';
    const count=(r:QuestionListItem[],...states:string[])=>r.filter(q=>states.includes(q.lifecycle_status)).length;
    const types=[...new Set(all.map(q=>JSON.stringify([q.subject_id,q.question_type])))];
    const parts:Summary[]=[
      {title:'Tổng hợp theo CLO',note:all.length+' câu hỏi · tính trên phiên bản hiện tại',
        columns:['CLO','Nháp','AI kiểm định','Chờ duyệt','Cần sửa','Từ chối','Đã duyệt','Lưu trữ','Tổng'],
        rows:group(clo,r=>[count(r,'DRAFT'),count(r,'AI_EVALUATING'),count(r,'AI_VERIFIED','HUMAN_REVIEWING'),
          count(r,'NEEDS_REVISION','AI_FAILED'),count(r,'REJECTED'),count(r,'COMPLETE'),count(r,'ARCHIVED'),r.length])},
      {title:'Độ phủ CLO × Bloom',note:'Số câu đã duyệt ở từng mức Bloom theo chuẩn đầu ra.',
        columns:['CLO',...Array.from({length:6},(_,i)=>'Bloom '+(i+1))],
        rows:group(clo,r=>Array.from({length:6},(_,i)=>r.filter(q=>q.lifecycle_status==='COMPLETE'&&q.bloom===i+1).length))},
      {title:'Theo dạng câu',columns:['Học phần','Dạng câu','Số câu','Tỉ lệ (%)'],rows:types.map(key=>{
        const [id,kind]=JSON.parse(key) as [string,string];
        const n=all.filter(q=>q.subject_id===id&&q.question_type===kind).length;
        return [subjects.data?.items.find(s=>s.id===id)?.name??id,kind,n,Math.round(100*n/all.length)];
      })},
      {title:'Theo người tạo',columns:['Giảng viên','Đã tạo','Chờ duyệt','Được duyệt','Cần sửa','Bị loại'],
        rows:group(q=>q.author_user_id,r=>[r.length,count(r,'AI_VERIFIED','HUMAN_REVIEWING'),count(r,'COMPLETE'),
          count(r,'NEEDS_REVISION','AI_FAILED'),count(r,'REJECTED')])},
      {title:'Theo nguồn gốc',columns:['Nguồn gốc','Số câu','Đã duyệt'],rows:group(q=>q.origin_type,r=>[r.length,count(r,'COMPLETE')])},
    ];
    return <main className="admin-jobs-page"><section className="jobs-header">
      <div><span>{user?.role==='ADMIN'?'Toàn hệ thống':'Học phần của tôi'}</span><h1>Bảng tổng kết câu hỏi</h1>
        <p>Số lượng câu theo CLO, Bloom, dạng câu, người tạo, nguồn gốc và hoạt động duyệt.</p></div>
      <div className="jobs-header-actions">
        <button className="jobs-secondary-button" disabled={!all.length} onClick={()=>downloadRows('tong-ket','xlsx',
          parts.flatMap(p=>[[p.title],p.columns,...p.rows.map(r=>r.map(String)),[]]))}><Icon icon={faFileExcel}/>Xuất XLSX</button>
        <button className="jobs-primary-button" onClick={refresh}><Icon icon={faRotateRight}/>Làm mới</button>
      </div>
    </section><section className="jobs-toolbar" aria-label="Bộ lọc bảng tổng kết">
      <div className="toolbar-field"><label htmlFor="summary-subject">Học phần</label>{selector}</div>
      <div className="toolbar-field"><label htmlFor="from">Tạo từ ngày</label><input id="from" type="date" value={from} onChange={e=>setFrom(e.target.value)}/></div>
      <div className="toolbar-field"><label htmlFor="until">Đến ngày</label><input id="until" type="date" value={until} onChange={e=>setUntil(e.target.value)}/></div>
    </section>{feedback}<div className="summary-stack">
      {parts.map(part=><SummaryTable key={part.title} {...part}/>)}
    </div></main>;
  }
  if(screen==='duyet-ai') return <main className="admin-ai-review-page">
    <section className="ai-review-toolbar"><div className="ai-review-toolbar__title"><span>Quản trị AI</span>
      <h1>Giám sát AI kiểm định</h1><p>Theo dõi điểm và minh chứng AI kiểm định (chỉ đọc). Lượt kiểm định được lưu theo phiên bản. Quyết định duyệt thuộc về giảng viên.</p></div>
      <div className="ai-review-actions"><Link to="/quan-ly" className="btn btn--outline">Câu hỏi</Link>
        <button onClick={refresh} className="btn btn--primary">Làm mới</button></div></section>
    <section className="ai-review-summary">{[['Cần xử lý','DRAFT'],['Đang kiểm tra','AI_EVALUATING'],['AI đạt','AI_VERIFIED'],['AI chưa đạt','AI_FAILED'],['Đã duyệt','COMPLETE']].map(([name,key])=>
      <button key={key} className={stage===key?'active':undefined} aria-pressed={stage===key} onClick={()=>setStage(key===stage?'':key)}><b>{num(key)}</b><span>{name}</span></button>)}</section>
    <section className="ai-review-layout"><div className="ai-review-list-panel"><div className="ai-review-filters">{search}</div>
      {feedback||(!visible.length&&<p className="ai-review-empty">Chưa có câu hỏi nào trong nhóm này.</p>)}
      <div className="ai-review-list">{visible.map(q=><button key={q.question_id} onClick={()=>setActive(q.question_id)}>{q.stem} · {q.evaluation_decision||q.lifecycle_status}</button>)}</div>
    </div><aside className="ai-review-detail-panel">{!active?<p className="ai-review-empty">Chọn một câu hỏi để xem kết quả thẩm định AI.</p>:
      detail.isError?<p role="alert">Không thể tải kết quả.</p>:<pre className="qb-detail">{JSON.stringify(detail.data?.evaluations,null,2)}</pre>}</aside></section>
  </main>;
  async function share(q:QuestionListItem,scope:QuestionListItem['share_scope']){
    try{await v3Api.updateShareScope(q.question_id,scope);await listing.refetch();setNotice('Đã cập nhật phạm vi chia sẻ.');}
    catch(e){setNotice(e instanceof Error?e.message:'Không cập nhật được phạm vi.');}
  }
  const teaching=user?.role==='TEACHER';
  const filterCount=[subject,language,type,from,until].filter(Boolean).length;
  const coverage=[
    {title:'Mức Bloom',key:(q:QuestionListItem)=>'Mức '+q.bloom, labels:Array.from({length:6},(_,i)=>'Mức '+(i+1))},
    {title:'Dạng câu hỏi',key:(q:QuestionListItem)=>q.question_type, labels:Array.from({length:7},(_,i)=>'TYPE-0'+(i+1))},
    {title:'Ngôn ngữ',key:(q:QuestionListItem)=>q.language, labels:['vi','en']},
  ];
  const exportList = (format:'csv'|'xlsx') => downloadRows('danh-sach-cau-hoi',format,[
    ['Mã câu hỏi','Học phần','Dạng câu','Phiên bản','Ngôn ngữ','Bloom','Trạng thái','Câu dẫn'],
    ...visible.map(q=>[q.question_id,q.subject_id,q.question_type,String(q.version_number),q.language,String(q.bloom),q.lifecycle_status,q.stem]),
  ]);
  return <main className="manage-page">
    <section className="page-hero"><div className="container manage-hero-row"><div>
      <div className="page-hero-badge">Khu vực quản lý</div><h1 className="page-hero-title">Quản lý ngân hàng câu hỏi</h1>
      <p className="page-hero-desc">Theo dõi, chỉnh sửa câu hỏi của bạn và gửi đi kiểm duyệt trước khi dùng cho đề thi.</p></div>
      <div className="manage-hero-actions">{teaching&&<Link to="/kiem-duyet" className="btn btn--outline"><Icon icon={faHourglassHalf}/> Câu chờ duyệt</Link>}
        <Link to="/lam-de-thi" className="btn btn--primary"><Icon icon={faRotate}/> {teaching?'Xuất đề Moodle':'Danh sách đề'}</Link></div></div></section>
    <section className="manage-body"><div className="container manage-grid"><div className="manage-main">
      <div className="stats-row">{[['Tổng câu hỏi',''],['Nháp','DRAFT'],['Chờ duyệt','AI_VERIFIED'],['Cần sửa','NEEDS_REVISION'],['Đã duyệt','COMPLETE']].map(([name,key])=>
        <button className={stage===key?'stat-card stat-card--active':'stat-card'} key={key} onClick={()=>setStage(key)}><b>{num(key)}</b><span>{name}</span></button>)}</div>
      <div className={'card coverage-panel'+(coverageOpen?'':' coverage-panel--collapsed')}>
        <button type="button" className="coverage-panel-header" aria-expanded={coverageOpen} onClick={()=>setCoverageOpen(!coverageOpen)}>
          <div><h3>Độ phủ ngân hàng</h3><span>Trong kết quả hiện tại</span></div>
          <div className="coverage-total"><b>{visible.length}</b><span>{visible.filter(q=>q.lifecycle_status==='COMPLETE').length} đã duyệt</span></div>
          <Icon icon={faChevronDown} className={'panel-chevron'+(coverageOpen?' panel-chevron--open':'')}/>
        </button>
        {coverageOpen&&<>
          <div className="coverage-grid">{coverage.map(group=>
            <section className="coverage-section" key={group.title}>
              <div className="coverage-section-title"><h4>{group.title}</h4></div>
              <div className="coverage-list">{group.labels.map(label=>
                <div key={label} className="coverage-row"><div className="coverage-row-meta">
                  <span>{label}</span><strong>{visible.filter(q=>group.key(q)===label).length}</strong></div></div>)}</div>
            </section>)}</div>
          <Link className="btn btn--outline" to="/tong-ket">Xem theo CLO và Bloom</Link>
        </>}
      </div>
      <div className="card list-card"><div className="list-card-header"><div className="list-card-title"><h3>Danh sách câu hỏi</h3>
        <span>{visible.length} / {all.length} câu đang hiển thị</span></div>
        {teaching&&<div className="list-actions">
          <Link to="/lien-he?tab=subject" className="btn btn--outline">+ Đề xuất môn học</Link>
          <Link to="/sinh-cau-hoi" className="btn btn--primary">+ Thêm câu hỏi</Link>
        </div>}</div>
        <div className="list-toolbar">{search}
          <button className={'toolbar-toggle'+(filtersOpen?' toolbar-toggle--open':'')} aria-expanded={filtersOpen}
            onClick={()=>setFiltersOpen(!filtersOpen)}><Icon icon={faFilter}/> Bộ lọc
            {filterCount>0 && <span className="toolbar-badge">{filterCount}</span>}</button>
          <button className={'toolbar-toggle'+(exchangeOpen?' toolbar-toggle--open':'')} aria-expanded={exchangeOpen}
            onClick={()=>setExchangeOpen(!exchangeOpen)}><Icon icon={faUpload}/> Xuất tệp</button>
        </div>
        {exchangeOpen&&<div className="toolbar-panel exchange-panel">
          <span>Xuất danh sách theo bộ lọc, không kèm đáp án</span>
          {(['csv','xlsx'] as const).map(f=><button className="btn btn--outline" key={f} disabled={!visible.length}
            onClick={()=>exportList(f)}>Xuất {f.toUpperCase()}</button>)}
        </div>}
        {filtersOpen&&<div className="toolbar-panel question-filter-panel">
          {selector}
          <select className="field-select" aria-label="Dạng câu hỏi" value={type} onChange={e=>setType(e.target.value)}>
            <option value="">Tất cả dạng câu hỏi</option>{coverage[1].labels.map(label=><option key={label}>{label}</option>)}
          </select>
          <select className="field-select" aria-label="Ngôn ngữ" value={language} onChange={e=>setLanguage(e.target.value)}>
            <option value="">Tất cả ngôn ngữ</option><option value="vi">Tiếng Việt</option><option value="en">Tiếng Anh</option>
          </select>
          <label>Từ ngày<input type="date" className="field-input" value={from} onChange={e=>setFrom(e.target.value)}/></label>
          <label>Đến ngày<input type="date" className="field-input" value={until} onChange={e=>setUntil(e.target.value)}/></label>
          <button className="btn btn--outline" onClick={()=>{setSubject('');setType('');setLanguage('');setFrom('');setUntil('');setTerm('');setStage('');}}>Xóa lọc</button>
        </div>}
        {feedback}
        {!!notice&&<p role="status">{notice}</p>}
        {!feedback&&!visible.length&&<p className="empty-note">Không có câu hỏi phù hợp.</p>}
        {visible.map(q=><article key={q.question_id} className="qb-row">
          <small>{q.question_type} · {q.lifecycle_status} · v{q.version_number}</small>
          <h3>{q.stem}</h3>
          {teaching&&<Link to={'/kiem-duyet?q='+encodeURIComponent(q.question_id)}>Xem chi tiết và phiên bản</Link>}
          {teaching&&(user.user_id===q.author_user_id||user.subject_memberships[q.subject_id]==='PHU_TRACH')&&
            <label>Chia sẻ <select value={q.share_scope} onChange={e=>void share(q,e.target.value as QuestionListItem['share_scope'])}>
              <option value="PRIVATE">Riêng tư</option><option value="SUBJECT">Học phần</option><option value="PROGRAM">Chương trình</option>
            </select></label>}
        </article>)}
      </div></div>
      <aside className="manage-side"><div className="card side-card"><h3>Tài liệu nguồn</h3>
        {documents.data?.items.length?documents.data.items.map(d=><p key={d.document_version_id}>{d.file_name}</p>):<p className="empty-note">Chưa có tài liệu nào.</p>}
        <Link to="/quan-ly-tai-lieu" className="btn btn--outline">+ Tải tài liệu mới</Link></div>
        <div className="card side-card"><h3>Luồng kiểm duyệt</h3><p>Mở chi tiết câu hỏi để kiểm tra bằng chứng, báo cáo AI và các phiên bản.</p></div></aside>
    </div></section>
  </main>;
}