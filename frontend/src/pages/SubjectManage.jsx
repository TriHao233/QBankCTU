import React, { useContext, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  addSubjectChapter,
  addSubjectLearningOutcome,
  listSubjects,
  proposeSubject,
  updateSubjectChapter,
} from '../api/catalog';
import { listQuestions } from '../api/questions';
import { permissionsForUser } from '../auth/permissions';
import { AuthContext } from '../context/AuthContext';
import { difficultyLabel, questionTypeLabel } from '../constants/generationEnums';
import '../css/SubjectManage.css';

const EMPTY_SUBJECT = { subject_code: '', subject_name: '', description: '' };
const EMPTY_CHAPTER = { chapter_code: '', chapter_name: '', sequence_no: 1, is_active: true };
const EMPTY_CLO = { clo_code: '', description: '', target_weight: 1, clo_type: 'KIEN_THUC', bloom_target: '' };

const SUBJECT_STATUS_LABEL = {
  DE_XUAT: 'Chờ Admin duyệt',
  HOAT_DONG: 'Đang hoạt động',
  TU_CHOI: 'Bị từ chối',
  NGUNG_HOAT_DONG: 'Ngưng hoạt động',
};
const MEMBER_ROLE_LABEL = { PHU_TRACH: 'Phụ trách', THAM_GIA: 'Tham gia' };
const CLO_STATUS_LABEL = { DE_XUAT: 'Chờ duyệt', HIEU_LUC: 'Hiệu lực', TU_CHOI: 'Bị từ chối', NGUNG: 'Ngưng' };
const CLO_TYPE_LABEL = { KIEN_THUC: 'Kiến thức', KY_NANG: 'Kỹ năng', TU_CHU_TRACH_NHIEM: 'Tự chủ & trách nhiệm' };
const BLOOM_LEVELS = [[1, 'Nhớ'], [2, 'Hiểu'], [3, 'Vận dụng'], [4, 'Phân tích'], [5, 'Đánh giá'], [6, 'Sáng tạo']];

const REVIEW_STATUS_LABEL = {
  DRAFT: 'Nháp',
  AI_CHECKING: 'Đang kiểm định AI',
  PENDING: 'Chờ duyệt',
  APPROVED: 'Đã duyệt',
  NEEDS_REVISION: 'Cần sửa',
  REJECTED: 'Từ chối',
};

const STATUS_FILTERS = [
  { value: 'active', label: 'Đang hoạt động' },
  { value: 'mine', label: 'Tôi tham gia' },
  { value: 'all', label: 'Tất cả' },
];

function refId(value) {
  if (!value) return '';
  if (typeof value === 'string') return value;
  return value.id || value._id || '';
}

function usageTotal(counts) {
  if (!counts) return 0;
  return Object.values(counts).reduce((sum, value) => sum + (Number(value) || 0), 0);
}

function subjectSearchText(subject) {
  return `${subject.subject_code || ''} ${subject.subject_name || ''} ${subject.description || ''}`.toLowerCase();
}

function subjectStatusOf(subject) {
  return subject?.status || (subject?.is_active === false ? 'NGUNG_HOAT_DONG' : 'HOAT_DONG');
}

function cloStatusOf(clo) {
  return clo?.status || (clo?.is_active === false ? 'NGUNG' : 'HIEU_LUC');
}

function sortActiveChildren(items = []) {
  return [...items].sort((left, right) => {
    const leftOff = left.is_active === false ? 1 : 0;
    const rightOff = right.is_active === false ? 1 : 0;
    return leftOff - rightOff || (left.sequence_no || 0) - (right.sequence_no || 0);
  });
}

function questionKind(question) {
  return questionTypeLabel((question.classification?.assessment_type || '').toLowerCase()) || 'Câu hỏi';
}

function questionBloom(question) {
  return question.classification?.bloom?.name || 'Chưa gắn Bloom';
}

function questionDifficulty(question) {
  return difficultyLabel(question.classification?.difficulty) || 'Chưa ước lượng';
}

function SubjectManage() {
  const navigate = useNavigate();
  const { user } = useContext(AuthContext);
  const permissions = permissionsForUser(user);
  const canProposeSubjects = permissions.includes('catalog.subjects.propose');

  const [subjects, setSubjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState(null);

  const [keyword, setKeyword] = useState('');
  const [statusFilter, setStatusFilter] = useState('active');
  const [selectedSubjectId, setSelectedSubjectId] = useState('');
  const [questionsBySubject, setQuestionsBySubject] = useState({});

  const [subjectModalOpen, setSubjectModalOpen] = useState(false);
  const [subjectForm, setSubjectForm] = useState(EMPTY_SUBJECT);

  const [childModal, setChildModal] = useState(null);
  const [chapterForm, setChapterForm] = useState(EMPTY_CHAPTER);
  const [cloForm, setCloForm] = useState(EMPTY_CLO);

  const fetchSubjects = async () => {
    setLoading(true);
    setError('');
    try {
      const items = await listSubjects();
      setSubjects(items);
      setSelectedSubjectId((current) => {
        if (current && items.some((subject) => refId(subject) === current)) return current;
        return refId(items.find((subject) => subjectStatusOf(subject) === 'HOAT_DONG') || items[0]);
      });
    } catch (err) {
      setError(err.message || 'Không tải được danh sách học phần');
    } finally {
      setLoading(false);
    }
  };

  const fetchSubjectQuestions = async (subjectId, { force = false } = {}) => {
    if (!subjectId) return;
    if (!force && questionsBySubject[subjectId]?.loaded) return;
    setQuestionsBySubject((current) => ({
      ...current,
      [subjectId]: { ...(current[subjectId] || {}), loading: true, error: '' },
    }));
    try {
      const result = await listQuestions({ subjectId, page: 1, pageSize: 6 });
      setQuestionsBySubject((current) => ({
        ...current,
        [subjectId]: {
          items: result.items || [],
          total: result.total || 0,
          loading: false,
          error: '',
          loaded: true,
        },
      }));
    } catch (err) {
      setQuestionsBySubject((current) => ({
        ...current,
        [subjectId]: {
          ...(current[subjectId] || {}),
          loading: false,
          error: err.message || 'Không tải được câu hỏi của học phần',
          loaded: true,
        },
      }));
    }
  };

  useEffect(() => {
    fetchSubjects();
  }, []);

  useEffect(() => {
    if (!selectedSubjectId) return;
    fetchSubjectQuestions(selectedSubjectId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedSubjectId]);

  useEffect(() => {
    if (!notice) return undefined;
    const timer = window.setTimeout(() => setNotice(''), 3200);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const visibleSubjects = useMemo(() => {
    const needle = keyword.trim().toLowerCase();
    return subjects.filter((subject) => {
      if (statusFilter === 'active' && subjectStatusOf(subject) !== 'HOAT_DONG') return false;
      if (statusFilter === 'mine' && !subject.my_member_role) return false;
      if (!needle) return true;
      return subjectSearchText(subject).includes(needle);
    });
  }, [subjects, keyword, statusFilter]);

  const selectedSubject = useMemo(
    () => subjects.find((subject) => refId(subject) === selectedSubjectId) || null,
    [subjects, selectedSubjectId],
  );

  const selectedQuestionState = questionsBySubject[selectedSubjectId] || {
    items: [],
    total: selectedSubject?.usage_counts?.questions || 0,
    loading: false,
    error: '',
    loaded: false,
  };

  const stats = useMemo(() => ({
    total: subjects.length,
    active: subjects.filter((item) => subjectStatusOf(item) === 'HOAT_DONG').length,
    owned: subjects.filter((item) => item.my_member_role === 'PHU_TRACH').length,
    questions: subjects.reduce((sum, item) => sum + (Number(item.usage_counts?.questions) || 0), 0),
  }), [subjects]);

  const activeChapters = sortActiveChildren(selectedSubject?.chapters || []);
  const activeClos = sortActiveChildren(selectedSubject?.learning_outcomes || []);

  const openCreateSubject = () => {
    setSubjectForm(EMPTY_SUBJECT);
    setSubjectModalOpen(true);
  };

  const closeSubjectModal = () => {
    if (saving) return;
    setSubjectModalOpen(false);
  };

  const handleSubmitSubject = async (event) => {
    event.preventDefault();
    if (!subjectForm.subject_code.trim() || !subjectForm.subject_name.trim()) {
      setError('Vui lòng nhập mã và tên học phần.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const saved = await proposeSubject({
        subject_code: subjectForm.subject_code.trim(),
        subject_name: subjectForm.subject_name.trim(),
        description: subjectForm.description.trim(),
      });
      const savedId = refId(saved);
      if (savedId) setSelectedSubjectId(savedId);
      setStatusFilter('all');
      setNotice('Đã gửi đề xuất học phần. Admin sẽ duyệt và phân công giảng viên phụ trách.');
      setSubjectModalOpen(false);
      await fetchSubjects();
    } catch (err) {
      setError(err.message || 'Gửi đề xuất học phần thất bại');
    } finally {
      setSaving(false);
    }
  };

  const openChildModal = (subject, mode, item = null) => {
    if (mode === 'chapter') {
      setChapterForm(item ? {
        chapter_code: item.chapter_code || '',
        chapter_name: item.chapter_name || '',
        sequence_no: item.sequence_no || 1,
        is_active: item.is_active !== false,
      } : {
        ...EMPTY_CHAPTER,
        sequence_no: (subject.chapters?.length || 0) + 1,
      });
    } else {
      setCloForm(EMPTY_CLO);
    }
    setChildModal({ subjectId: refId(subject), mode, itemId: item ? refId(item) : null });
  };

  const closeChildModal = () => {
    if (saving) return;
    setChildModal(null);
  };

  const handleSubmitChild = async (event) => {
    event.preventDefault();
    if (!childModal) return;
    const { subjectId, mode, itemId } = childModal;
    setSaving(true);
    setError('');
    try {
      if (mode === 'chapter') {
        if (!chapterForm.chapter_code.trim() || !chapterForm.chapter_name.trim()) {
          setError('Vui lòng nhập mã và tên chương.');
          return;
        }
        const payload = {
          chapter_code: chapterForm.chapter_code.trim(),
          chapter_name: chapterForm.chapter_name.trim(),
          sequence_no: Number(chapterForm.sequence_no) || 1,
          is_active: chapterForm.is_active,
        };
        if (itemId) await updateSubjectChapter(subjectId, itemId, payload);
        else await addSubjectChapter(subjectId, payload);
        setNotice(itemId ? 'Đã cập nhật chương.' : 'Đã thêm chương mới.');
      } else {
        if (!cloForm.clo_code.trim() || !cloForm.description.trim()) {
          setError('Vui lòng nhập mã CLO và mô tả.');
          return;
        }
        await addSubjectLearningOutcome(subjectId, {
          clo_code: cloForm.clo_code.trim(),
          description: cloForm.description.trim(),
          target_weight: Number(cloForm.target_weight) || 0,
          clo_type: cloForm.clo_type,
          bloom_target: cloForm.bloom_target ? Number(cloForm.bloom_target) : null,
        });
        setNotice('Đã gửi đề xuất CLO. CLO có hiệu lực sau khi Admin duyệt.');
      }
      setChildModal(null);
      await fetchSubjects();
    } catch (err) {
      setError(err.message || 'Lưu thất bại');
    } finally {
      setSaving(false);
    }
  };

  const toggleChapterActive = async (subject, chapter) => {
    setBusyId(refId(chapter));
    setError('');
    try {
      await updateSubjectChapter(refId(subject), refId(chapter), { is_active: chapter.is_active === false });
      await fetchSubjects();
    } catch (err) {
      setError(err.message || 'Không thể đổi trạng thái');
    } finally {
      setBusyId(null);
    }
  };

  const goToQuestionManager = (subjectId = selectedSubjectId) => {
    if (!subjectId) return;
    navigate(`/quan-ly?subject_id=${encodeURIComponent(subjectId)}`);
  };

  return (
    <main className="subject-manage-page">
      <section className="subject-workspace">
        <div className="container">
          <div className="subject-topbar">
            <div>
              <h1>Quản lý học phần</h1>
              <p>
                Xem học phần bạn phụ trách hoặc tham gia, đề xuất học phần/CLO mới và theo dõi câu hỏi của từng học phần.
              </p>
            </div>
            <div className="subject-topbar-actions">
              <button type="button" className="btn btn--outline" onClick={fetchSubjects} disabled={loading}>
                Làm mới
              </button>
              {canProposeSubjects && (
                <button type="button" className="btn btn--primary" onClick={openCreateSubject}>
                  Đề xuất học phần
                </button>
              )}
            </div>
          </div>

          <div className="subject-stat-grid">
            <div><b>{stats.total}</b><span>Tổng học phần</span></div>
            <div><b>{stats.active}</b><span>Đang hoạt động</span></div>
            <div><b>{stats.owned}</b><span>Bạn phụ trách</span></div>
            <div><b>{stats.questions}</b><span>Câu hỏi đã gắn</span></div>
          </div>

          {error && <p className="subject-alert subject-alert--error">{error}</p>}
          {notice && <p className="subject-alert subject-alert--ok">{notice}</p>}

          <div className="subject-shell">
            <aside className="subject-sidebar" aria-label="Danh sách học phần">
              <div className="subject-sidebar-head">
                <input
                  className="field-input subject-search"
                  placeholder="Tìm mã, tên hoặc mô tả..."
                  value={keyword}
                  onChange={(event) => setKeyword(event.target.value)}
                />
                <div className="subject-segments">
                  {STATUS_FILTERS.map((filter) => (
                    <button
                      type="button"
                      key={filter.value}
                      className={statusFilter === filter.value ? 'is-active' : ''}
                      onClick={() => setStatusFilter(filter.value)}
                    >
                      {filter.label}
                    </button>
                  ))}
                </div>
              </div>

              {loading ? (
                <p className="empty-note">Đang tải học phần...</p>
              ) : visibleSubjects.length === 0 ? (
                <p className="empty-note">
                  {keyword
                    ? 'Không tìm thấy học phần phù hợp.'
                    : canProposeSubjects
                      ? 'Chưa có học phần nào trong bộ lọc này.'
                      : 'Bạn chưa được phân công vào học phần nào.'}
                </p>
              ) : (
                <div className="subject-list">
                  {visibleSubjects.map((subject) => {
                    const id = refId(subject);
                    const counts = subject.usage_counts || {};
                    const activeChapterCount = (subject.chapters || []).filter((chapter) => chapter.is_active !== false).length;
                    const activeCloCount = (subject.learning_outcomes || []).filter((clo) => cloStatusOf(clo) === 'HIEU_LUC').length;
                    return (
                      <button
                        type="button"
                        className={`subject-row ${selectedSubjectId === id ? 'is-selected' : ''} ${subjectStatusOf(subject) !== 'HOAT_DONG' ? 'is-muted' : ''}`}
                        key={id}
                        onClick={() => setSelectedSubjectId(id)}
                      >
                        <span className="subject-row-code">{subject.subject_code}</span>
                        <span className="subject-row-main">
                          <b>{subject.subject_name}</b>
                          <small>{counts.questions || 0} câu hỏi · {activeChapterCount} chương · {activeCloCount} CLO</small>
                        </span>
                        <span className="subject-row-tags">
                          {subject.my_member_role && <span>{MEMBER_ROLE_LABEL[subject.my_member_role]}</span>}
                          {subjectStatusOf(subject) !== 'HOAT_DONG' && <span>{SUBJECT_STATUS_LABEL[subjectStatusOf(subject)]}</span>}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
            </aside>

            <section className="subject-panel" aria-label="Chi tiết học phần">
              {!selectedSubject ? (
                <div className="subject-placeholder">
                  <h2>Chọn một học phần</h2>
                  <p>Chi tiết học phần, chương, CLO và câu hỏi sẽ hiển thị tại đây.</p>
                </div>
              ) : (
                <>
                  <header className="subject-detail-header">
                    <div>
                      <span className="subject-code-pill">{selectedSubject.subject_code}</span>
                      <h2>{selectedSubject.subject_name}</h2>
                      {selectedSubject.description && <p>{selectedSubject.description}</p>}
                      <div className="subject-meta-strip">
                        <span>{SUBJECT_STATUS_LABEL[subjectStatusOf(selectedSubject)]}</span>
                        <span>
                          {selectedSubject.my_member_role
                            ? `Bạn: giảng viên ${MEMBER_ROLE_LABEL[selectedSubject.my_member_role].toLowerCase()}`
                            : 'Bạn không thuộc học phần này'}
                        </span>
                        <span>
                          {(selectedSubject.members || []).filter((item) => item.member_role === 'PHU_TRACH').length} phụ trách ·{' '}
                          {(selectedSubject.members || []).filter((item) => item.member_role === 'THAM_GIA').length} tham gia
                        </span>
                        {selectedSubject.status_reason && <span>Lý do: {selectedSubject.status_reason}</span>}
                      </div>
                    </div>
                    <div className="subject-action-stack">
                      <button type="button" className="btn btn--outline" onClick={() => goToQuestionManager()}>
                        Quản lý câu hỏi
                      </button>
                    </div>
                  </header>

                  <div className="subject-summary-grid">
                    <div><b>{activeChapters.length}</b><span>Chương</span></div>
                    <div><b>{activeClos.length}</b><span>CLO</span></div>
                    <div><b>{selectedSubject.usage_counts?.documents || 0}</b><span>Tài liệu</span></div>
                    <div><b>{selectedSubject.usage_counts?.questions || 0}</b><span>Câu hỏi</span></div>
                    <div><b>{selectedSubject.usage_counts?.exams || 0}</b><span>Đề thi</span></div>
                  </div>

                  <div className="subject-detail-grid">
                    <div className="detail-block">
                      <div className="detail-head">
                        <h3>Chương</h3>
                        {selectedSubject.can_manage && (
                          <button type="button" className="link-button" onClick={() => openChildModal(selectedSubject, 'chapter')}>
                            Thêm chương
                          </button>
                        )}
                      </div>
                      {activeChapters.length ? (
                        <ul className="detail-list">
                          {activeChapters.map((chapter) => (
                            <li key={refId(chapter)} className={chapter.is_active === false ? 'is-off' : ''}>
                              <div>
                                <b>{chapter.chapter_code}</b>
                                <span>{chapter.chapter_name}</span>
                                <small>{chapter.usage_counts?.questions || 0} câu hỏi</small>
                              </div>
                              {selectedSubject.can_manage && (
                                <div className="detail-actions">
                                  <button type="button" onClick={() => openChildModal(selectedSubject, 'chapter', chapter)}>Sửa</button>
                                  <button
                                    type="button"
                                    disabled={busyId === refId(chapter)}
                                    onClick={() => toggleChapterActive(selectedSubject, chapter)}
                                  >
                                    {chapter.is_active === false ? 'Bật' : 'Tắt'}
                                  </button>
                                </div>
                              )}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="detail-empty">Chưa có chương nào.</p>
                      )}
                    </div>

                    <div className="detail-block">
                      <div className="detail-head">
                        <h3>Chuẩn đầu ra</h3>
                        {selectedSubject.can_manage && (
                          <button type="button" className="link-button" onClick={() => openChildModal(selectedSubject, 'clo')}>
                            Đề xuất CLO
                          </button>
                        )}
                      </div>
                      {activeClos.length ? (
                        <ul className="detail-list">
                          {activeClos.map((clo) => (
                            <li key={refId(clo)} className={cloStatusOf(clo) !== 'HIEU_LUC' ? 'is-off' : ''}>
                              <div>
                                <b>{clo.clo_code}</b>
                                <span>{clo.description}</span>
                                <small>
                                  {CLO_TYPE_LABEL[clo.clo_type] || 'Kiến thức'} · Trọng số {clo.target_weight ?? 1}
                                  {clo.bloom_target ? ` · Bloom ≤ ${clo.bloom_target}` : ''} · {CLO_STATUS_LABEL[cloStatusOf(clo)]}
                                </small>
                              </div>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="detail-empty">Chưa có CLO nào.</p>
                      )}
                    </div>
                  </div>

                  <div className="question-preview">
                    <div className="detail-head">
                      <div>
                        <h3>Câu hỏi trong học phần</h3>
                        <p>Chỉ xem nhanh. Sửa và duyệt câu hỏi thực hiện ở module Quản lý câu hỏi.</p>
                      </div>
                      <div className="question-preview-actions">
                        <button
                          type="button"
                          className="btn btn--outline"
                          disabled={selectedQuestionState.loading}
                          onClick={() => fetchSubjectQuestions(selectedSubjectId, { force: true })}
                        >
                          Tải lại
                        </button>
                        <button type="button" className="btn btn--primary" onClick={() => goToQuestionManager()}>
                          Xem tất cả
                        </button>
                      </div>
                    </div>

                    {selectedQuestionState.error && (
                      <p className="subject-alert subject-alert--error">{selectedQuestionState.error}</p>
                    )}
                    {selectedQuestionState.loading ? (
                      <p className="empty-note">Đang tải câu hỏi...</p>
                    ) : selectedQuestionState.items.length ? (
                      <>
                        <div className="question-readonly-list">
                          {selectedQuestionState.items.map((question) => (
                            <article className="question-readonly-item" key={question.id}>
                              <div className="question-readonly-head">
                                <span>{question.question_code}</span>
                                <b>{REVIEW_STATUS_LABEL[question.review_status] || question.review_status}</b>
                              </div>
                              <p>{question.content}</p>
                              <div className="question-readonly-tags">
                                <span>{questionKind(question)}</span>
                                <span>{questionBloom(question)}</span>
                                <span>{questionDifficulty(question)}</span>
                                {(question.clos || []).slice(0, 3).map((clo, index) => (
                                  <span key={refId(clo.id || clo) || `${clo.code || clo.clo_code || 'clo'}-${index}`}>
                                    {clo.code || clo.clo_code || 'CLO'}
                                  </span>
                                ))}
                              </div>
                            </article>
                          ))}
                        </div>
                        {selectedQuestionState.total > selectedQuestionState.items.length && (
                          <p className="question-preview-more">
                            Còn {selectedQuestionState.total - selectedQuestionState.items.length} câu hỏi khác trong học phần này.
                          </p>
                        )}
                      </>
                    ) : (
                      <p className="detail-empty">Học phần này chưa có câu hỏi nào.</p>
                    )}
                  </div>
                </>
              )}
            </section>
          </div>
        </div>
      </section>

      {subjectModalOpen && (
        <div className="modal-overlay" onClick={closeSubjectModal}>
          <form className="modal-card" onClick={(event) => event.stopPropagation()} onSubmit={handleSubmitSubject}>
            <h3 className="modal-title">Đề xuất học phần mới</h3>
            <p className="field-hint">Admin duyệt đề xuất, khai báo CLO và phân công giảng viên phụ trách trước khi học phần hoạt động.</p>

            <div className="field-group">
              <label className="field-label">Mã học phần</label>
              <input
                className="field-input"
                value={subjectForm.subject_code}
                maxLength={40}
                placeholder="CT101"
                onChange={(event) => setSubjectForm({ ...subjectForm, subject_code: event.target.value })}
              />
            </div>

            <div className="field-group">
              <label className="field-label">Tên học phần</label>
              <input
                className="field-input"
                value={subjectForm.subject_name}
                maxLength={200}
                placeholder="Cấu trúc dữ liệu và giải thuật"
                onChange={(event) => setSubjectForm({ ...subjectForm, subject_name: event.target.value })}
              />
            </div>

            <div className="field-group">
              <label className="field-label">Mô tả</label>
              <textarea
                className="field-input field-textarea"
                rows={3}
                value={subjectForm.description}
                placeholder="Mô tả ngắn về nội dung học phần..."
                onChange={(event) => setSubjectForm({ ...subjectForm, description: event.target.value })}
              />
            </div>

            <div className="modal-actions">
              <button type="button" className="btn btn--outline" onClick={closeSubjectModal} disabled={saving}>Hủy</button>
              <button type="submit" className="btn btn--primary" disabled={saving}>
                {saving ? 'Đang gửi...' : 'Gửi đề xuất'}
              </button>
            </div>
          </form>
        </div>
      )}

      {childModal && (
        <div className="modal-overlay" onClick={closeChildModal}>
          <form className="modal-card" onClick={(event) => event.stopPropagation()} onSubmit={handleSubmitChild}>
            <h3 className="modal-title">
              {childModal.mode === 'chapter'
                ? (childModal.itemId ? 'Sửa chương' : 'Thêm chương')
                : 'Đề xuất CLO'}
            </h3>

            {childModal.mode === 'chapter' ? (
              <>
                <div className="field-group">
                  <label className="field-label">Mã chương</label>
                  <input
                    className="field-input"
                    value={chapterForm.chapter_code}
                    maxLength={40}
                    placeholder="C1"
                    onChange={(event) => setChapterForm({ ...chapterForm, chapter_code: event.target.value })}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Tên chương</label>
                  <input
                    className="field-input"
                    value={chapterForm.chapter_name}
                    maxLength={200}
                    placeholder="Giới thiệu về cấu trúc dữ liệu"
                    onChange={(event) => setChapterForm({ ...chapterForm, chapter_name: event.target.value })}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Thứ tự</label>
                  <input
                    type="number"
                    min={1}
                    className="field-input"
                    value={chapterForm.sequence_no}
                    onChange={(event) => setChapterForm({ ...chapterForm, sequence_no: event.target.value })}
                  />
                </div>
                <label className="subject-switch">
                  <input
                    type="checkbox"
                    checked={chapterForm.is_active}
                    onChange={(event) => setChapterForm({ ...chapterForm, is_active: event.target.checked })}
                  />
                  Đang sử dụng
                </label>
              </>
            ) : (
              <>
                <div className="field-group">
                  <label className="field-label">Mã CLO</label>
                  <input
                    className="field-input"
                    value={cloForm.clo_code}
                    maxLength={40}
                    placeholder="CLO1"
                    onChange={(event) => setCloForm({ ...cloForm, clo_code: event.target.value })}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Mô tả chuẩn đầu ra</label>
                  <textarea
                    className="field-input field-textarea"
                    rows={3}
                    maxLength={500}
                    value={cloForm.description}
                    placeholder="Sinh viên có khả năng phân tích độ phức tạp thuật toán..."
                    onChange={(event) => setCloForm({ ...cloForm, description: event.target.value })}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Trọng số mục tiêu (0 - 1)</label>
                  <input
                    type="number"
                    min={0}
                    max={1}
                    step={0.05}
                    className="field-input"
                    value={cloForm.target_weight}
                    onChange={(event) => setCloForm({ ...cloForm, target_weight: event.target.value })}
                  />
                </div>
                <div className="field-group">
                  <label className="field-label">Loại CLO</label>
                  <select
                    className="field-input"
                    value={cloForm.clo_type}
                    onChange={(event) => setCloForm({ ...cloForm, clo_type: event.target.value })}
                  >
                    {Object.entries(CLO_TYPE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                  </select>
                </div>
                <div className="field-group">
                  <label className="field-label">Bloom mục tiêu (mức tối đa)</label>
                  <select
                    className="field-input"
                    value={cloForm.bloom_target}
                    onChange={(event) => setCloForm({ ...cloForm, bloom_target: event.target.value })}
                  >
                    <option value="">Chưa khai báo</option>
                    {BLOOM_LEVELS.map(([level, label]) => <option key={level} value={level}>{level} - {label}</option>)}
                  </select>
                </div>
              </>
            )}

            <div className="modal-actions">
              <button type="button" className="btn btn--outline" onClick={closeChildModal} disabled={saving}>Hủy</button>
              <button type="submit" className="btn btn--primary" disabled={saving}>
                {saving ? 'Đang lưu...' : 'Lưu'}
              </button>
            </div>
          </form>
        </div>
      )}
    </main>
  );
}

export default SubjectManage;
