import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faArrowLeft,faArrowRight } from '@fortawesome/free-solid-svg-icons';
import '../css/RegisterPage.css';
import { useEffect, useState } from 'react';
import { useAuth } from '../AuthContext';
import { exchangeAuthorizationCode, startOidcPkceRedirect } from '../oidc';

export function LoginPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [errorMsg, setErrorMsg] = useState<string>('');
  const [redirecting, setRedirecting] = useState<boolean>(false);

  useEffect(() => {
    const reset = () => setRedirecting(false);
    window.addEventListener('pageshow', reset);
    return () => window.removeEventListener('pageshow', reset);
  }, []);

  useEffect(() => {
    if (user) navigate(user.role === 'ADMIN' ? '/tong-quan' : '/trang-chu', { replace: true });
  }, [user, navigate]);

  const handleOidcLogin = async () => {
    setErrorMsg('');
    setRedirecting(true);
    try {
      await startOidcPkceRedirect();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Không thể chuyển hướng tới cổng OIDC');
      setRedirecting(false);
    }
  };

  return (
    <div className="login-page">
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
          <div className="auth-panel auth-panel--left" tabIndex={0}>
            <div className="panel-content">
              <div className="panel-badge">Ngân hàng câu hỏi AI</div>
              <h2 className="panel-heading">
                Chào mừng bạn
                <br />
                trở lại QBankCTU
              </h2>
              <p className="panel-desc">
                Đăng nhập để truy cập hệ thống sinh và quản lý ngân hàng câu hỏi
                thông minh của Đại học Cần Thơ.
              </p>
              <div className="panel-stats">
                <div className="ps-item">
                  <span className="ps-num">Multi-LLM</span>
                  <span className="ps-label">Đánh giá AI đa mô hình</span>
                </div>
                <div className="ps-divider"></div>
                <div className="ps-item">
                  <span className="ps-num">Bloom</span>
                  <span className="ps-label">Phân loại tư duy</span>
                </div>
              </div>
            </div>
            <div className="panel-deco" aria-hidden="true">
              <div className="deco-circle deco-circle--1"></div>
              <div className="deco-circle deco-circle--2"></div>
            </div>
          </div>

          <div className="auth-panel auth-panel--right">
            <div className="form-wrap">
              <div className="form-header">
                <h1 className="form-title">Đăng nhập</h1>
                <p className="form-subtitle">
                  Chưa có tài khoản?{" "}
                  <Link to="/dang-ky" className="form-link">
                    Yêu cầu tài khoản
                  </Link>
                </p>
              </div>

              {errorMsg && <p className="auth-notice auth-notice--error" role="alert">{errorMsg}</p>}
              <div className="auth-form">
                <p className="form-subtitle">Dùng tài khoản do trường cấp. Bạn sẽ nhập email và mật khẩu tại cổng xác thực OIDC.</p>
                <button className="btn-submit" type="button" disabled={redirecting}
                  aria-label="Đăng nhập qua cổng OIDC (Authorization Code + PKCE S256)"
                  onClick={() => void handleOidcLogin()}>
                  {redirecting ? 'Đang chuyển tới cổng OIDC...' : 'Đăng nhập'} <FontAwesomeIcon icon={faArrowRight}/>
                </button>
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

export function OidcCallbackPage() {
  const [params] = useSearchParams();
  const { refreshUser } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string>('');

  useEffect(() => {
    const code = params.get('code');
    const state = params.get('state') || '';
    if (!code) {
      setError('Thiếu authorization code từ OIDC Provider.');
      return;
    }
    exchangeAuthorizationCode(code, state)
      .then(() => refreshUser())
      .then(() => {
        const path = sessionStorage.getItem('qbank-return');
        sessionStorage.removeItem('qbank-return');
        navigate(path && /^\/[a-z0-9-]+(?:\/[\w-]+)?$/.test(path) ? path : '/', { replace: true });
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Trao đổi mã PKCE thất bại'));
  }, [params, refreshUser, navigate]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 p-6">
      <div className="rounded-xl bg-white p-6 shadow max-w-md w-full text-center">
        {error ? (
          <><p role="alert" className="auth-notice auth-notice--error">{error}</p>
            <Link className="btn btn--primary" to="/dang-nhap" replace>Đăng nhập lại</Link></>
        ) : (
          <p className="text-slate-700 text-sm">Đang hoàn tất xác thực OIDC PKCE S256...</p>
        )}
      </div>
    </div>
  );
}
