import { Link } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faArrowLeft,faCheck,faUser,faEnvelope,faIdCard,faBuilding,faArrowRight } from '@fortawesome/free-solid-svg-icons';
export function RegisterPage(){
  return (<div className="register-page">
      <header className="topbar">
        <Link to="/trang-chu" className="topbar-brand">
          <img
            src={`${import.meta.env.BASE_URL}images/qbankctu-logo.png`}
            alt="QBankCTU"
            className="topbar-logo"
          />
          <div>
            <span className="topbar-title">QBankCTU</span>
            <span className="topbar-sub">Đại Học Cần Thơ</span>
          </div>
        </Link>
        <Link to="/trang-chu" className="topbar-back">
          <FontAwesomeIcon icon={faArrowLeft} />
          Trang chủ
        </Link>
      </header>

      <main className="auth-wrapper">
        <div className="auth-card">
          <div className="auth-panel auth-panel--left">
            <div className="panel-content">
              <h2 className="panel-heading">
                Bắt đầu
                <em>ngay hôm nay</em>
              </h2>
              <p className="panel-desc">
                Tạo tài khoản giảng viên để sinh câu hỏi từ tài liệu học phần.
                Tài khoản mới được quản trị viên kích hoạt trước khi sử dụng.
              </p>
              <ul className="panel-perks">
                <li className="perk-item">
                  <span className="perk-icon">
                    <FontAwesomeIcon icon={faCheck} />
                  </span>
                  Sinh câu hỏi nháp từ PDF, DOCX bằng RAG
                </li>
                <li className="perk-item">
                  <span className="perk-icon">
                    <FontAwesomeIcon icon={faCheck} />
                  </span>
                  Phân loại tự động theo 6 cấp Bloom
                </li>
                <li className="perk-item">
                  <span className="perk-icon">
                    <FontAwesomeIcon icon={faCheck} />
                  </span>
                  Người duyệt kiểm định trước khi dùng
                </li>
                <li className="perk-item">
                  <span className="perk-icon">
                    <FontAwesomeIcon icon={faCheck} />
                  </span>
                  Xuất đề tương thích với Moodle
                </li>
              </ul>
            </div>
          </div>

          <div className="auth-panel auth-panel--right"><div className="form-wrap">
    <div className="form-header"><h1 className="form-title">Tạo tài khoản</h1>
    <p className="form-subtitle">Đã có tài khoản? <Link to="/dang-nhap" className="form-link">Đăng nhập</Link></p></div>
    <p className="form-subtitle">Quản trị viên đơn vị sẽ tiếp nhận yêu cầu và hướng dẫn bạn đăng nhập qua cổng xác thực.</p>
    <div className="divider"><span>Yêu cầu tài khoản qua email</span></div>
    <form className="auth-form" onSubmit={e=>{
        e.preventDefault();
        const body = Array.from(new FormData(e.currentTarget).entries()).map(([key,value])=>key+' – '+value).join('\n');
        window.location.href = 'mailto:?subject=QBankCTU&body='+encodeURIComponent(body);
    }}>
      {[
        {label:'Họ và tên',icon:faUser,hint:'Nguyễn Văn A',auto:'name'},
        {label:'Email',icon:faEnvelope,hint:'example@ctu.edu.vn',auto:'email'},
        {label:'Mã số cán bộ (MSCB)',icon:faIdCard,hint:'Ví dụ: CB01234'},
        {label:'Trường',icon:faBuilding,hint:'Nhập tên trường',auto:'organization'},
        {label:'Khoa / Bộ môn',icon:faBuilding,hint:'Nhập tên khoa hoặc bộ môn'},
      ].map(({label,icon,hint,auto},i)=>
        <div className="field-group" key={label}>
          <label className="field-label" htmlFor={'register-'+i}>{label}</label>
          <div className="field-wrap"><FontAwesomeIcon className="field-icon" icon={icon}/>
            <input id={'register-'+i} placeholder={hint} autoComplete={auto} className="field-input" name={label}
              type={label==='Email'?'email':'text'} required maxLength={120}/>
          </div>
        </div>)}
      <p className="form-subtitle">Chọn quản trị viên làm người nhận trong ứng dụng email. Không gửi mật khẩu.</p>
      <button className="btn-submit" type="submit">Soạn email yêu cầu <FontAwesomeIcon icon={faArrowRight}/></button>
    </form>
  </div></div></div></main></div>);
}
