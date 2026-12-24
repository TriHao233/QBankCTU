"""Independent document supplement to the fixed 56 slots. No candidate is replaced."""
import os
from pathlib import Path

import run_exp10_and_50plus as exp

SECTIONS=[
    ("vi","Phiếu mượn", "Khi mượn thiết bị, giảng viên xuất trình thẻ, ký phiếu nhận rồi kiểm tra tem của thiết bị. Phiếu chỉ có hiệu lực trong ngày ký. Nếu tem bị rách, giảng viên phải báo cho thủ kho trước khi rời quầy."),
    ("en","Return checks", "On return the clerk checks both the inventory number and the seal. The return is logged only if both checks succeed. A missing charging cable is recorded separately and does not block the return."),
    ("vi","Gia hạn","Mỗi lượt mượn được gia hạn tối đa một lần. Thủ kho chỉ gia hạn khi không có yêu cầu đặt trước và người mượn nộp đơn trước ngày đến hạn. Thiết bị đang bảo trì không được gia hạn."),
    ("en","Late notices","An automated notice is sent at 09:00 on the first working day after the due date. The notice includes the inventory number, the original due date and the return desk location."),
    ("vi","Mã tình trạng","Kho dùng mã S cho thiết bị sẵn sàng, mã M cho thiết bị bảo trì và mã B cho thiết bị đang được mượn. Mỗi thiết bị chỉ có một mã tình trạng tại một thời điểm."),
    ("en","Intake procedure","First, the clerk assigns a unique inventory number. Second, the technician tests the new device. Third, the supervisor signs the test report. Finally, the clerk marks the device available for loan. Each step must finish before the next begins."),
    ("vi","Đặt trước","Khi có nhiều yêu cầu đặt trước cùng một thiết bị, lớp thực hành đã có lịch được ưu tiên hơn yêu cầu cá nhân. Trong cùng nhóm ưu tiên, yêu cầu đến trước được phục vụ trước. Nếu hai yêu cầu đến cùng lúc, thủ kho phải xin ý kiến trưởng phòng."),
]


def fixture():
    sections=[dict(sec_id=f"loan-{i}",lang=lang,heading=[title],concept=title,text=text)
              for i,(lang,title,text) in enumerate(SECTIONS,1)]
    doc,ret,scope,units=exp._build_benchmark_retriever(sections,"ver-loan-31","loan.md")
    for unit,section in zip(units,sections,strict=True):
        fact=section["text"]
        matches=[s.span_id for s in doc.source_spans if s.evidence_eligible and s.exact_text==fact]
        assert len(matches)==1
        unit.source_span_ids=matches
        unit.definition=fact
        unit.atomic_facts=[fact]
    return doc,ret,scope,units


if __name__=="__main__":
    out=Path("/out/repair/second/cohort.jsonl")
    out.parent.mkdir(exist_ok=True)
    os.environ["V31_COHORT_PATH"]=str(out)
    doc,ret,scope,units=fixture()
    slots=[dict(question_type=f"TYPE-0{i+1}",lang=lang,sec_idx=i,difficulty="MEDIUM")
           for i,(lang,_,_) in enumerate(SECTIONS)]
    exp._run_generator_batch(model_name="qwen3.5:4b", model_family="qwen3.5", base_url="http://ollama:11434",
                             slots=slots,retriever=ret,scope=scope,kus_by_idx=units)
