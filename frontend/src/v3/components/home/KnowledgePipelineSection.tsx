import { useState } from 'react';
import PipelineDiagram2D from './PipelineDiagram2D';

export const PIPELINE_STAGES = [
  {
    id: 'document',
    label: 'Tài liệu',
    detail: 'Giáo trình, bài giảng, đề cương PDF/DOCX. Bản scan đi qua OCR trước khi vào pipeline.',
  },
  {
    id: 'rag',
    label: 'RAG',
    detail: 'Văn bản được chunking, nhúng vector và lập chỉ mục để truy xuất đúng ngữ cảnh nguồn.',
  },
  {
    id: 'llm',
    label: 'LLM',
    detail: 'Mô hình ngôn ngữ lớn sinh câu hỏi từ ngữ cảnh đã truy xuất, không sinh từ trí nhớ mô hình.',
  },
  {
    id: 'draft',
    label: 'Câu hỏi nháp',
    detail: 'Kết quả vào trạng thái Nháp kèm loại câu hỏi và cấp độ Bloom — chưa phải dữ liệu chính thức.',
  },
  {
    id: 'review',
    label: 'Kiểm duyệt',
    detail: 'Người duyệt đối chiếu nguồn rồi phê duyệt, hoặc trả lại để giảng viên chỉnh sửa.',
  },
  {
    id: 'moodle',
    label: 'Moodle',
    detail: 'Câu hỏi đã duyệt được chuyển đổi sang GIFT/XML và đồng bộ về ngân hàng câu hỏi Moodle.',
  },
];

export default function KnowledgePipelineSection() {
  const [activeIndex, setActiveIndex] = useState<number | null>(null);
  return (
    <section className="pipeline" id="pipeline" aria-labelledby="pipeline-heading">
      <div className="container">
        <div className="pipeline-head">
          <h2 className="pipeline-heading" id="pipeline-heading">
            Sáu chặng xử lý tri thức trước khi thành câu hỏi
          </h2>
          <p className="pipeline-lede">
            Không có bước nào bị bỏ qua và không có câu hỏi nào tự động vào ngân hàng.
            Di chuột hoặc dùng phím Tab qua từng chặng để xem hệ thống làm gì ở đó.
          </p>
        </div>

        <div className="pipeline-stage">
          <PipelineDiagram2D activeIndex={activeIndex} />
        </div>

        <ol className="pipeline-stages">
          {PIPELINE_STAGES.map((stage, i) => (
            <li key={stage.id}>
              <button
                type="button"
                className={`pipeline-stage-btn${activeIndex === i ? ' is-active' : ''}`}
                aria-pressed={activeIndex === i}
                onMouseEnter={() => setActiveIndex(i)}
                onMouseLeave={() => setActiveIndex(null)}
                onFocus={() => setActiveIndex(i)}
                onBlur={() => setActiveIndex(null)}
                /* Not a toggle: a real click is preceded by mouseenter,
                   which already set activeIndex to i — a toggle against
                   that stale-looking value cancels itself back to null
                   on every click. Just set; mouseleave/blur clears it,
                   same as hover. */
                onClick={() => setActiveIndex(i)}
              >
                <span className="pipeline-stage-num">{String(i + 1).padStart(2, '0')}</span>
                <span className="pipeline-stage-label">{stage.label}</span>
                <span className="pipeline-stage-detail">{stage.detail}</span>
              </button>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
