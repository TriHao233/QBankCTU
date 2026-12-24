import { Link, useSearchParams } from 'react-router-dom';
import { useAuth } from '../AuthContext';
import '../css/ContactPage.css';
const CONTACT_EMAIL = 'haob2203553@student.ctu.edu.vn';
const IconEmail = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="2" y="4" width="20" height="16" rx="2" /><path d="M22 6l-10 7L2 6" /></svg>
);
const IconPhone = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.127.96.361 1.903.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0 1 22 16.92z" /></svg>
);
const IconPin = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" /><circle cx="12" cy="10" r="3" /></svg>
);

function PublicContactInfo({ teacherView = false }) {
  const projectLeadCard = (
    <div className="info-card" key="project-lead">
      <span className="info-label">Chủ nhiệm đề tài</span>
      <h3>Trương Trí Hào</h3>
      <p className="info-card__sub">B2203553 · Lớp DI2296F1</p>
      <p className="info-card__detail">Kỹ Thuật Phần Mềm (CT. CLC) · Khoá 48</p>
      <ul className="info-list">
        <li><IconEmail /><a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a></li>
        <li><IconPhone /><span>0399 348 365</span></li>
      </ul>
    </div>
  );

  const supervisorCard = (
    <div className="info-card info-card--muted" key="supervisor">
      <span className="info-label">Cán bộ hướng dẫn</span>

      <div className="supervisor-entry">
        <h3>TS. Phan Phương Lan</h3>
        <p className="info-card__detail">Tiến sĩ, GVCC Khoa Công Nghệ Phần Mềm, Trường Công Nghệ Thông Tin &amp; Truyền Thông, Đại học Cần Thơ</p>
      </div>

      <div className="supervisor-divider" />

      <div className="supervisor-entry">
        <h3>KS. Trương Phúc Vĩnh</h3>
        <p className="info-card__detail">Kỹ sư ngành Kỹ Thuật Phần Mềm, Trường Công Nghệ Thông Tin &amp; Truyền Thông, Đại học Cần Thơ</p>
      </div>
    </div>
  );

  return (
    <div className="contact-info">
      <div className="info-card">
        <span className="info-label">Đơn vị thực hiện</span>
        <h3>Trường Công Nghệ Thông Tin &amp; Truyền Thông</h3>
        <p className="info-card__sub">Đại học Cần Thơ</p>
        <ul className="info-list">
          <li>
            <IconPin />
            <span>Khu II, Đường 3/2, phường Xuân Khánh, quận Ninh Kiều, TP Cần Thơ</span>
          </li>
          <li className="info-list__item-stack">
            <IconEmail />
            <span>
              <small className="info-list__label">Email tiếp nhận liên hệ</small>
              <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>
            </span>
          </li>
        </ul>
      </div>

      {teacherView ? [supervisorCard, projectLeadCard] : [projectLeadCard, supervisorCard]}
    </div>
  );
}
function SupportForm() {
  const [params]=useSearchParams();
  return (
    <form className="contact-form" onSubmit={event => {
      event.preventDefault();
      const form = new FormData(event.currentTarget);
      const subject = '[QBankCTU] ' + form.get('category') + ' – ' + form.get('title');
      window.location.href = 'mailto:' + CONTACT_EMAIL + '?subject=' + encodeURIComponent(subject)
        + '&body=' + encodeURIComponent(String(form.get('details')));
    }}>
      <h2 className="form-card-title">Gửi yêu cầu hỗ trợ</h2>
      <p className="form-card-sub">Kiểm tra nội dung trước khi gửi trong ứng dụng email. Không ghi mật khẩu hoặc nội dung đề thi.</p>
      <div className="field-group">
        <label className="field-label" htmlFor="support-category">Loại yêu cầu</label>
        <select id="support-category" name="category" className="field-select"
          defaultValue={params.get('tab')==='subject'?'Đề xuất học phần':'Hỗ trợ kỹ thuật'}>
          <option>Hỗ trợ kỹ thuật</option><option>Đề xuất học phần</option>
          <option>Thông tin tài khoản</option><option>Góp ý</option>
        </select>
      </div>
      <div className="field-group">
        <label className="field-label" htmlFor="support-title">Tiêu đề</label>
        <input className="field-input" name="title" id="support-title" required maxLength={100}/>
      </div>
      <div className="field-group">
        <label className="field-label" htmlFor="support-details">Nội dung</label>
        <textarea className="field-input" name="details" id="support-details" rows={6} required maxLength={800}/>
      </div>
      <button className="btn btn--primary" type="submit">Soạn email yêu cầu</button>
    </form>
  );
}

export function ContactPage() {
  const { user } = useAuth();
  return (
    <main className={user ? 'contact-page contact-page--teacher' : 'contact-page'}>
      <section className="page-hero">
        <div className="container">
          <div className="page-hero-badge">Liên hệ</div>
          <h1 className="page-hero-title">{user ? 'Trung tâm hỗ trợ' : 'Kết nối với nhóm nghiên cứu QBankCTU'}</h1>
          <p className="page-hero-desc">{user ? 'Gửi yêu cầu cho nhóm nghiên cứu và theo dõi phản hồi qua email.'
            : 'Góp ý về đề tài hoặc đề xuất hợp tác, vui lòng gửi email cho nhóm nghiên cứu. Người dùng hệ thống đăng nhập để soạn yêu cầu hỗ trợ.'}</p>
        </div>
      </section>
      <section className="contact-body">
        <div className="container contact-grid">
          {user ? (
            <details className="teacher-contact-other" open>
              <summary>
                <span className="teacher-contact-other__heading">
                  <strong>Thông tin liên hệ khác</strong>
                  <small>Kênh liên hệ của đơn vị và nhóm thực hiện</small>
                </span>
                <span className="teacher-contact-other__toggle" aria-hidden="true">⌄</span>
              </summary>
              <PublicContactInfo teacherView/>
            </details>
          ) : <PublicContactInfo/>}
          <div className="contact-right">
            {user ? <SupportForm/> : (
              <div className="contact-panel contact-anonymous">
                <h2 className="form-card-title">Gửi yêu cầu hỗ trợ</h2>
                <p className="form-card-sub">
                  Giảng viên và người duyệt đăng nhập để soạn yêu cầu hỗ trợ. Bạn có thể theo dõi phản hồi của nhóm nghiên cứu trong hộp thư.
                </p>
                <div className="contact-anonymous__actions">
                  <Link to="/dang-nhap" onClick={() => sessionStorage.setItem('qbank-return', '/lien-he')}
                    className="btn btn--primary">Đăng nhập để gửi yêu cầu</Link>
                  <a href={'mailto:' + CONTACT_EMAIL + '?subject=' + encodeURIComponent('[QBankCTU] Góp ý / hợp tác')}
                    className="btn btn--outline">Gửi email cho nhóm</a>
                </div>
              </div>
            )}
          </div>
        </div>
      </section>
    </main>
  );
}
