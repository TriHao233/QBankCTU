"""EXP-12. Keep the 36 original pairs separate from new hard cases. No threshold tuning."""
import json
from pathlib import Path

import torch

from modules.generation.generator_v3 import SemanticQuestionDeduplicator
from modules.rag.hybrid_v3 import BgeM3CPUProvider
from run_cpu_rag_dedup_ocr_benchmarks import _eval_dedup_36

TEST = [
    (False, "CLO1/2", "Độ phức tạp tốt nhất của quicksort là gì?", "Độ phức tạp xấu nhất của quicksort là gì?"),
    (False, "operation", "Hãy mô tả thao tác push trên ngăn xếp.", "Hãy mô tả thao tác pop trên ngăn xếp."),
    (False, "objective", "Describe a B-tree search.", "Compute the cost of a B-tree search."),
    (False, "entity", "What is the worst case complexity of mergesort?", "What is the worst case complexity of quicksort?"),
    (False, "CLO1/3", "Nhận diện cấu trúc FIFO.", "Thiết kế hàng đợi FIFO bằng hai ngăn xếp."),
    (False, "negation", "Which transition is valid?", "Which transition is NOT valid?"),
    (True, "alias", "Hàng đợi có tuân thủ FIFO không?", "Queue có hoạt động theo nguyên tắc vào trước ra trước không?"),
    (True, "paraphrase", "What is a primary key?", "Give the definition of a primary key."),
    (True, "case", "How does polling work?", "HOW DOES POLLING WORK?"),
    (True, "paraphrase", "Kiểm soát đồng thời lạc quan là gì?", "Hãy định nghĩa kiểm soát đồng thời lạc quan."),
    (True, "alias", "Expand the abbreviation RRF.", "What does RRF stand for?"),
    (True, "order", "Đồ thị có chu trình âm khi nào?", "Khi nào đồ thị có chu trình âm?"),
]


if __name__=="__main__":
    torch.set_num_threads(3)
    m = BgeM3CPUProvider()
    calibration = _eval_dedup_36(m)
    result = []
    for truth,label,left,right in TEST:
        check = SemanticQuestionDeduplicator(embedding_provider=m)
        check.is_duplicate_or_register("a",left)
        duplicate, reason = check.is_duplicate_or_register("b",right)
        result.append(dict(truth=truth,label=label,left=left,right=right,pred=duplicate,reason=reason))
    Path("/out/dedup.json").write_text(json.dumps(dict(calibration=calibration, test=result,
        calibration_cosine=.84, runtime_cosine=.88, fuzzy=90),ensure_ascii=False),"utf8")
