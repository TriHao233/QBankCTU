import { useState, useRef, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import {
  faUser,
  faCalendarCheck,
  faSignOutAlt,
  faChevronDown,
  faListCheck,
  faBook,
  faFileLines,
  faClockRotateLeft,
  faEnvelope,
} from '@fortawesome/free-solid-svg-icons';
import { useAuth } from '../AuthContext';
import { canAccessPath } from '../navigation';

import './UserProfileMenu.css';

// Pages reachable by the role but not shown in the header menu.
const ACCOUNT_LINKS = [
  { to: '/quan-ly-hoc-phan', label: 'Học phần của tôi', icon: faBook },
  { to: '/quan-ly-tai-lieu', label: 'Quản lý tài liệu', icon: faFileLines, skipRoles: ['Teacher'] },
  { to: '/lich-cong-viec', label: 'Lịch công việc', icon: faCalendarCheck },
  { to: '/lien-he?tab=all', label: 'Yêu cầu liên hệ', icon: faEnvelope, skipRoles: ['Teacher'] },
  { to: '/nhat-ky-he-thong', label: 'Nhật ký hệ thống', icon: faClockRotateLeft },
  { to: '/quan-ly-job', label: 'Hàng đợi tác vụ', icon: faListCheck },
];

const UserProfileMenu = () => {
  const [isOpen, setIsOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();

  // Lấy dữ liệu user và hàm logout từ AuthContext
  const { user, logout } = useAuth();

  // Xử lý đóng menu khi click ra ngoài
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
        menuRef.current?.querySelector<HTMLButtonElement>('.user-menu-trigger')?.focus();
      }
    };
    document.addEventListener('keydown', handleEscape);
    return () => document.removeEventListener('keydown', handleEscape);
  }, [isOpen]);

  const handleLogout = async () => {
    await logout();
    navigate('/dang-nhap'); // Chuyển hướng về đăng nhập
  };

  // Tránh lỗi render nếu trạng thái user chưa sẵn sàng
  if (!user) return null;

  // Trích xuất thông tin hiển thị (Dựa trên cấu trúc UserInfo trả về từ PostgreSQL)
  const roleLabel = {
    Admin: 'Quản trị viên',
    Teacher: 'Giảng viên',
  };
  const displayName = user.full_name || 'Người dùng';
  const role = user.role === 'ADMIN' ? 'Admin' : 'Teacher';
  const displayRole = roleLabel[role] || user.role || 'Người dùng';
  const menuLinks = ACCOUNT_LINKS.filter((link) => (
    !link.skipRoles?.includes(role) && canAccessPath(user, link.to.split('?')[0])
  ));

  // Tự động generate avatar dựa trên tên người dùng


  return (
    <div className="user-menu-container" ref={menuRef}>
      <button
        type="button"
        className={`user-menu-trigger ${isOpen ? 'active' : ''}`}
        onClick={() => setIsOpen(!isOpen)}
        aria-label={`Tài khoản ${displayName}`}
        aria-expanded={isOpen}
        aria-controls={isOpen ? 'header-account-panel' : undefined}
      >
        <span aria-hidden="true" className="user-avatar initials">{displayName.trim().split(/\s+/).slice(-1)[0]?.slice(0,1)}</span>
        <span className="user-identity">
          <span className="user-name">{displayName}</span>
          <span className="user-role">{displayRole}</span>
        </span>
        <FontAwesomeIcon icon={faChevronDown} className="user-chevron" />
      </button>

      {isOpen && (
        <div className="user-dropdown" id="header-account-panel">
          <div className="dropdown-header">
            <span aria-hidden="true" className="dropdown-avatar initials">{displayName.trim().split(/\s+/).slice(-1)[0]?.slice(0,1)}</span>
            <div className="dropdown-identity">
              <p className="dropdown-name">{displayName}</p>
              <p className="dropdown-role">{displayRole}</p>
            </div>
          </div>

          <div className="dropdown-divider"></div>

          <Link to="/ho-so" className="dropdown-item" onClick={() => setIsOpen(false)}>
            <FontAwesomeIcon icon={faUser} className="dropdown-icon" />
            Hồ sơ cá nhân
          </Link>

          {menuLinks.map((link) => (
            <Link key={link.to} to={link.to} className="dropdown-item" onClick={() => setIsOpen(false)}>
              <FontAwesomeIcon icon={link.icon} className="dropdown-icon" />
              {link.label}
            </Link>
          ))}

          <div className="dropdown-divider"></div>

          <button className="dropdown-item text-danger" onClick={handleLogout}>
            <FontAwesomeIcon icon={faSignOutAlt} className="dropdown-icon" />
            Đăng xuất
          </button>
        </div>
      )}
    </div>
  );
};

export default UserProfileMenu;
