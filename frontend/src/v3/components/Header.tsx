import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import {
  faBars, faBell, faRightToBracket, faXmark,
  faCircleInfo, faHouse, faWandMagicSparkles, faFilePen, faBookOpen,
  faEnvelope, faClipboardCheck, faChartLine, faLayerGroup, faUsers,
  faClockRotateLeft, faListCheck, faGraduationCap, faCircleQuestion,
  faRobot, faChartColumn, faFileLines, faCalendarCheck,
} from '@fortawesome/free-solid-svg-icons';
import { useAuth } from '../AuthContext';
import { canAccessPath } from '../navigation';
import { useQuery } from '@tanstack/react-query';
import { v3Api } from '../api';
import UserProfileMenu from './UserProfileMenu';
import './Header.css';

const navIcons: Record<string, typeof faHouse> = {
  'Giới thiệu': faCircleInfo,
  'Trang chủ': faHouse,
  'Sinh câu hỏi': faWandMagicSparkles,
  'Làm đề thi': faFilePen,
  'Đề thi': faFilePen,
  'Xem đề thi': faFilePen,
  'Hướng dẫn': faBookOpen,
  'Liên hệ': faEnvelope,
  'Hàng kiểm duyệt': faClipboardCheck,
  'Kiểm duyệt': faClipboardCheck,
  'Tác vụ': faListCheck,
  'Tổng quan': faChartLine,
  'Danh mục': faLayerGroup,
  'Người dùng': faUsers,
  'Nhật ký': faClockRotateLeft,
  'Lịch sử': faClockRotateLeft,
  'Hàng đợi': faListCheck,
  'Thống kê': faChartColumn,
  'Moodle': faGraduationCap,
  'Câu hỏi': faCircleQuestion,
  'Giám sát AI kiểm định': faRobot,
  'Giám sát AI': faRobot,
  'Bảng tổng kết': faChartColumn,
  'Tài liệu': faFileLines,
  'Lịch công việc': faCalendarCheck,
};

const Header = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const navMenuRef = useRef<HTMLElement>(null);
  const notificationRef = useRef<HTMLDivElement>(null);

  // Lấy trạng thái user từ AuthContext thay vì tự check localStorage
  const { user, loading } = useAuth();
  const role = user?.role === 'ADMIN' ? 'Admin' : user ? 'Teacher' : null;
  const signedIn = Boolean(user) && !loading;
  const [notificationOpen, setNotificationOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const jobs = useQuery({ queryKey: ['notification-jobs', user?.user_id], queryFn: () => v3Api.listJobs(),
    enabled: signedIn && notificationOpen });
  const notifications = jobs.data?.items.slice(0, 6) ?? [];
  useEffect(() => {
    if (!notificationOpen) return;
    function close(e: MouseEvent | KeyboardEvent) {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !notificationRef.current?.contains(e.target as Node)) {
        setNotificationOpen(false);
        if (e instanceof KeyboardEvent) notificationRef.current?.querySelector('button')?.focus();
      }
    }
    document.addEventListener('keydown',close);
    document.addEventListener('mousedown',close);
    return () => {
      document.removeEventListener('keydown',close);
      document.removeEventListener('mousedown',close);
    };
  }, [notificationOpen]);

  const navGroups = [
    {
      id: 'public',
      label: 'Chung',
      items: [
        { path: '/trang-chu', label: 'Trang chủ' },
        { path: '/gioi-thieu', label: 'Giới thiệu', guestOnly: true },
      ],
    },
    {
      id: 'teacher',
      label: 'Giảng viên',
      items: [
        { path: '/sinh-cau-hoi', label: 'Sinh câu hỏi', teaser: true },
        { path: '/quan-ly', label: 'Câu hỏi' },
        { path: '/quan-ly-tai-lieu', label: 'Tài liệu' },
        { path: '/lam-de-thi', label: 'Làm đề thi', teaser: true },
      ],
    },
    {
      id: 'reviewer',
      label: 'Người duyệt',
      items: [
        { path: '/kiem-duyet', label: 'Hàng kiểm duyệt' },
        { path: '/tong-ket', label: 'Bảng tổng kết' },
        { path: '/lich-cong-viec', label: 'Lịch công việc' },
      ],
    },
    {
      id: 'support',
      label: 'Hỗ trợ',
      items: [
        { path: '/huong-dan', label: 'Hướng dẫn' },
        { path: '/lien-he', label: 'Liên hệ' },
      ],
    },
  ];
  const adminNavGroup = {
    id: 'admin',
    label: 'Quản trị',
    items: [
      { path: '/tong-quan', label: 'Tổng quan' },
      { path: '/kiem-duyet', label: 'Kiểm duyệt' },
      { path: '/duyet-ai', label: 'Giám sát AI' },
      { path: '/tong-ket', label: 'Bảng tổng kết' },
      { path: '/quan-ly', label: 'Câu hỏi' },
      { path: '/lam-de-thi', label: 'Đề thi' },
      { path: '/danh-muc', label: 'Danh mục' },
      { path: '/quan-ly-nguoi-dung', label: 'Người dùng' },
      { path: '/quan-ly-moodle', label: 'Moodle' },
    ],
  };
  const roleNavGroups = role === 'Admin' ? [adminNavGroup] : navGroups;
  const isNavItemVisible = (item: {path: string; guestOnly?: boolean; teaser?: boolean}) => {
    if (!signedIn) return item.teaser || canAccessPath(null, item.path);
    if (item.guestOnly) return false;
    return canAccessPath(user, item.path);
  };
  const visibleNavGroups = roleNavGroups
    .map((group) => ({ ...group, items: group.items.filter(isNavItemVisible) }))
    .filter((group) => group.items.length > 0);
  const showSectionLabels = signedIn && visibleNavGroups.length > 1;

  useEffect(() => {
    const menu = navMenuRef.current;
    const activeLink = menu?.querySelector('.nav-link--active');
    if (menu && activeLink) {
      const menuRect = menu.getBoundingClientRect();
      const linkRect = activeLink.getBoundingClientRect();
      const overflowsLeft = linkRect.left < menuRect.left + 8;
      const overflowsRight = linkRect.right > menuRect.right - 8;
      if (overflowsLeft || overflowsRight) {
        // Keep scroll inside the menu track; avoid centering (leaves chopped labels
        // flush against the brand and looks like the logo is covering the nav).
        activeLink.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'auto' });
      }
    }
    setMobileNavOpen(false);
  }, [location.pathname, role, signedIn]);

  useEffect(() => {
    if (!mobileNavOpen) return undefined;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMobileNavOpen(false);
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [mobileNavOpen]);

  return (
    <header
      className={`navbar ${role === 'Admin' ? 'navbar--admin' : ''}`}
      id="navbar"
      style={{ '--header-background': `url("${import.meta.env.BASE_URL}images/header-background.png")` } as React.CSSProperties}
    >
      <div className="nav-container">
        <div className="nav-brand">
          <Link to="/" className="nav-brand-link">
            <img
              src={`${import.meta.env.BASE_URL}images/qbankctu-header-logo.png`}
              alt="QBankCTU - Đại học Cần Thơ"
              className="nav-logo"
            />
          </Link>
        </div>

        <nav className="nav-menu" aria-label="Điều hướng chính" ref={navMenuRef}>
          {visibleNavGroups.map((group) => (
            <div
              key={group.id}
              className={`nav-section nav-section--${group.id}`}
            >
              {showSectionLabels && <span className="nav-section-label">{group.label}</span>}
              <div className="nav-section-links">
                {group.items.map((link) => {
                  const isActive = location.pathname === link.path
                    || location.pathname.startsWith(`${link.path}/`);
                  return (
                    <Link
                      key={link.path}
                      to={link.path}
                      className={`nav-link ${isActive ? 'nav-link--active' : ''}`}
                      title={!signedIn && !canAccessPath(null, link.path) ? 'Đăng nhập để sử dụng chức năng này' : undefined}
                    >
                      <FontAwesomeIcon icon={navIcons[link.label]} className="nav-link-icon" aria-hidden="true" />
                      <span>{link.label}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="nav-actions">
          {/* Kiểm tra user từ Context để render nút Đăng nhập hoặc Menu User */}
          {user ? (
            <>
              <div className="notification-menu" ref={notificationRef}>
                <button
                  type="button"
                  className="notification-button" aria-label="Thông báo" aria-expanded={notificationOpen}
                  onClick={() => setNotificationOpen(!notificationOpen)}>
                  <FontAwesomeIcon icon={faBell} />
                </button>
                {notificationOpen && <div className="notification-panel">
                  <div className="notification-panel__head"><b>Thông báo tác vụ</b></div>
                  <div className="notification-list">
                    {jobs.isPending ? <p>Đang tải thông báo...</p> : jobs.isError ? <p role="alert">Không tải được tác vụ.</p> :
                      notifications.length ? notifications.map(job => (
                        <button key={job.job_id} className="notification-item" onClick={()=>{
                          setNotificationOpen(false);
                          navigate(user.role === 'ADMIN' ? '/quan-ly-job' : '/lich-cong-viec');
                        }}><span>{job.job_type}</span><small>{job.status}</small></button>
                      )) : <p>Chưa có thông báo.</p>}
                  </div>
                </div>}
              </div>
              <UserProfileMenu />
            </>
          ) : (
            <Link
              to="/dang-nhap"
              className={`btn btn--login ${loading ? 'btn--login-pending' : ''}`}
              aria-label="Đăng nhập"
              aria-busy={loading}
            >
              <FontAwesomeIcon icon={faRightToBracket} className="btn-icon" />
              <span>Đăng nhập</span>
            </Link>
          )}
          <button
            type="button"
            className="mobile-nav-toggle"
            aria-label={mobileNavOpen ? 'Đóng menu điều hướng' : 'Mở menu điều hướng'}
            aria-expanded={mobileNavOpen}
            aria-controls="mobile-navigation"
            onClick={() => setMobileNavOpen((current) => !current)}
          >
            <FontAwesomeIcon icon={mobileNavOpen ? faXmark : faBars} />
          </button>
        </div>
      </div>

      {mobileNavOpen && (
        <div className="mobile-nav-backdrop" onClick={() => setMobileNavOpen(false)}>
          <nav
            className="mobile-nav-panel"
            id="mobile-navigation"
            aria-label="Điều hướng di động"
            onClick={(event) => event.stopPropagation()}
          >
            {visibleNavGroups.map((group) => (
              <section className="mobile-nav-section" key={group.id}>
                <span className="mobile-nav-section-label">{group.label}</span>
                <div className="mobile-nav-links">
                  {group.items.map((link) => {
                    const isActive = location.pathname === link.path
                      || location.pathname.startsWith(`${link.path}/`);
                    return (
                      <Link
                        key={link.path}
                        to={link.path}
                        className={`mobile-nav-link ${isActive ? 'mobile-nav-link--active' : ''}`}
                        title={!signedIn && !canAccessPath(null, link.path) ? 'Đăng nhập để sử dụng chức năng này' : undefined}
                        onClick={() => setMobileNavOpen(false)}
                      >
                        <FontAwesomeIcon icon={navIcons[link.label]} className="nav-link-icon" aria-hidden="true" />
                        <span>{link.label}</span>
                      </Link>
                    );
                  })}
                </div>
              </section>
            ))}
          </nav>
        </div>
      )}
    </header>
  );
};

export default Header;
