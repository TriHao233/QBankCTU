import { z } from 'zod';

export const QuestionTypeValues = [
  'TYPE-01',
  'TYPE-02',
  'TYPE-03',
  'TYPE-04',
  'TYPE-05',
  'TYPE-06',
  'TYPE-07',
] as const;

export type QuestionTypeCode = (typeof QuestionTypeValues)[number];

export const LoginFormSchema = z.object({
  email: z.string().email('Email không hợp lệ'),
  password: z.string().min(6, 'Mật khẩu tối thiểu 6 ký tự'),
});
export type LoginFormValues = z.infer<typeof LoginFormSchema>;

export const BlueprintPlanFormSchema = z.object({
  subject_id: z.string().min(1, 'Chọn học phần'),
  document_version_id: z.string().min(1, 'Chọn phiên bản tài liệu'),
  total_questions: z.coerce.number().int().min(1).max(50),
  language: z.enum(['vi', 'en']),
  allowed_question_types: z.array(z.enum(QuestionTypeValues)).min(1, 'Chọn ít nhất 1 dạng câu hỏi'),
  auto_evaluate: z.boolean(),
  enable_refinement: z.boolean(),
});
export type BlueprintPlanFormValues = z.infer<typeof BlueprintPlanFormSchema>;

/**
 * Mandatory 7-item Lecturer Review Checklist — ALL default to false, ALL must be true to APPROVE (BR-010/BR-011).
 */
export const MandatoryChecklistSchema = z.object({
  verified_correct_answer: z.boolean().refine((v) => v, 'Bắt buộc xác nhận đáp án đúng'),
  verified_source_evidence: z.boolean().refine((v) => v, 'Bắt buộc xác nhận bằng chứng nguồn'),
  verified_unambiguous_stem: z.boolean().refine((v) => v, 'Bắt buộc xác nhận thân câu hỏi rõ ràng'),
  verified_options_and_distractors: z.boolean().refine((v) => v, 'Bắt buộc xác nhận phương án nhiễu'),
  verified_clo_alignment: z.boolean().refine((v) => v, 'Bắt buộc xác nhận khớp CLO'),
  verified_bloom_and_predicted_difficulty: z.boolean().refine((v) => v, 'Bắt buộc xác nhận Bloom & độ khó dự kiến'),
  approved_for_designated_scope: z.boolean().refine((v) => v, 'Bắt buộc xác nhận phạm vi học phần'),
});

export const HumanReviewFormSchema = z.object({
  decision: z.enum(['APPROVE', 'REJECT', 'REQUEST_REVISION']),
  checklist: z.object({
    verified_correct_answer: z.boolean(),
    verified_source_evidence: z.boolean(),
    verified_unambiguous_stem: z.boolean(),
    verified_options_and_distractors: z.boolean(),
    verified_clo_alignment: z.boolean(),
    verified_bloom_and_predicted_difficulty: z.boolean(),
    approved_for_designated_scope: z.boolean(),
  }),
  comment: z.string(),
  rejection_reason: z.string(),
}).superRefine((val, ctx) => {
  if (val.decision === 'APPROVE') {
    const res = MandatoryChecklistSchema.safeParse(val.checklist);
    if (!res.success) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        message: 'Phê duyệt COMPLETE yêu cầu tự đánh dấu đầy đủ 7/7 tiêu chí kiểm duyệt.',
        path: ['checklist'],
      });
    }
  } else if (!val.rejection_reason.trim() && !val.comment.trim()) {
    ctx.addIssue({
      code: z.ZodIssueCode.custom,
      message: 'BR-021: Từ chối hoặc yêu cầu sửa bắt buộc ghi rõ lý do.',
      path: ['rejection_reason'],
    });
  }
});
export type HumanReviewFormValues = z.infer<typeof HumanReviewFormSchema>;

export const ExamAssembleFormSchema = z.object({
  subject_id: z.string().min(1),
  title: z.string().min(3, 'Nhập tiêu đề đề thi (>= 3 ký tự)'),
  total_questions: z.coerce.number().int().min(1).max(100),
  variant_codes_csv: z.string().min(1),
});
export type ExamAssembleFormValues = z.infer<typeof ExamAssembleFormSchema>;

export const LearningOutcomeSchema = z.object({
  code: z.string().trim().min(2, 'Mã cần ít nhất hai ký tự.').max(32, 'Mã quá dài.'),
  description: z.string().trim().min(5, 'Mô tả cần ít nhất năm ký tự.'),
  min: z.number().int().min(1).max(6),
  max: z.number().int().min(1).max(6),
}).refine(({ min, max }) => min <= max, {
  path: ['max'], message: 'Bloom tối đa phải lớn hơn hoặc bằng mức tối thiểu.',
});
export type LearningOutcome = z.infer<typeof LearningOutcomeSchema>;
