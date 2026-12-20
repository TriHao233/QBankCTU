import {canAccessPath} from '../navigation';
import { describe, expect, it } from 'vitest';
import { V3_API_BASE } from '../api';
import { computePkceS256Challenge } from '../oidc';
import { BlueprintPlanFormSchema, HumanReviewFormSchema, LearningOutcomeSchema } from '../schemas';

describe('QBankCTU V3 Final Strict Frontend Contracts', () => {
  it('enforces single authoritative /api/v3 namespace (FIX-09)', () => {
    expect(V3_API_BASE).toBe('/api/v3');
    expect(V3_API_BASE.includes('/api/v1')).toBe(false);
  });

  it('computes RFC 7636 S256 PKCE code challenge accurately', async () => {
    // Standard RFC 7636 Appendix B test vector
    const verifier = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk';
    const challenge = await computePkceS256Challenge(verifier);
    expect(challenge).toBe('E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM');
  });

  it('blocks APPROVE when any of the 7 mandatory checklist items is unchecked (FIX-11)', () => {
    const partial = HumanReviewFormSchema.safeParse({
      decision: 'APPROVE',
      checklist: {
        verified_correct_answer: true,
        verified_source_evidence: true,
        verified_unambiguous_stem: true,
        verified_options_and_distractors: true,
        verified_clo_alignment: true,
        verified_bloom_and_predicted_difficulty: true,
        approved_for_designated_scope: false,
      },
      comment: '',
      rejection_reason: '',
    });
    expect(partial.success).toBe(false);
  });

  it('requires explicit reason when rejecting a question (BR-021)', () => {
    const emptyReject = HumanReviewFormSchema.safeParse({
      decision: 'REJECT',
      checklist: {
        verified_correct_answer: false,
        verified_source_evidence: false,
        verified_unambiguous_stem: false,
        verified_options_and_distractors: false,
        verified_clo_alignment: false,
        verified_bloom_and_predicted_difficulty: false,
        approved_for_designated_scope: false,
      },
      comment: '',
      rejection_reason: '',
    });
    expect(emptyReject.success).toBe(false);
  });

  it('accepts valid 7/7 checklist APPROVE and valid CP-SAT blueprint plan', () => {
    const okReview = HumanReviewFormSchema.safeParse({
      decision: 'APPROVE',
      checklist: {
        verified_correct_answer: true,
        verified_source_evidence: true,
        verified_unambiguous_stem: true,
        verified_options_and_distractors: true,
        verified_clo_alignment: true,
        verified_bloom_and_predicted_difficulty: true,
        approved_for_designated_scope: true,
      },
      comment: 'Verified',
      rejection_reason: '',
    });
    expect(okReview.success).toBe(true);

    const okPlan = BlueprintPlanFormSchema.safeParse({
      subject_id: 'subj-ct177',
      document_version_id: 'dver_123',
      total_questions: 5,
      language: 'vi',
      allowed_question_types: ['TYPE-01', 'TYPE-06', 'TYPE-07'],
      auto_evaluate: true,
      enable_refinement: true,
    });
    expect(okPlan.success).toBe(true);
  });
});

describe('Official learning outcomes', () => {
  const valid = { code: ' CLO1 ', description: 'Vận dụng quy tắc', min: 2, max: 4 };
  it('normalizes codes and rejects blank names', () => {
    expect(LearningOutcomeSchema.parse(valid).code).toBe('CLO1');
    expect(LearningOutcomeSchema.safeParse({ ...valid, description: '       ' }).success).toBe(false);
  });
  it('requires an ordered Bloom interval between 1 and 6', () => {
    for (const [min, max] of [[2, 1], [0, 1], [2, 7], [1.5, 4]]) {
      expect(LearningOutcomeSchema.safeParse({ ...valid, min, max }).success).toBe(false);
    }
    expect(LearningOutcomeSchema.safeParse({ ...valid, min: 6, max: 6 }).success).toBe(true);
  });
});

describe('Vietnamese route access',()=>{
  const account={user_id:'id',email:'example@example.invalid',full_name:'Test',subject_memberships:{}};
  const teacher={...account,role:'TEACHER'} as const;
  const admin={...account,role:'ADMIN'} as const;
  it('keeps administrative operations outside teacher routes',()=>{
    for(const path of ['tong-quan','danh-muc','duyet-ai','nhat-ky-he-thong','quan-ly-nguoi-dung','quan-ly-job','quan-ly-moodle']){
      expect(canAccessPath(teacher,'/'+path)).toBe(false);
      expect(canAccessPath(admin,'/'+path)).toBe(true);
    }
    for(const path of ['kiem-duyet','sinh-cau-hoi','quan-ly-hoc-phan']){
      expect(canAccessPath(admin,'/'+path)).toBe(false);
      expect(canAccessPath(teacher,'/'+path)).toBe(true);
    }
  });
  it('blocks guests and unlisted routes',()=>{
    expect(canAccessPath(null,'/lam-de-thi/id')).toBe(false);
    expect(canAccessPath(teacher,'/lam-de-thi/id')).toBe(true);
    expect(canAccessPath(admin,'/unknown')).toBe(false);
    expect(canAccessPath(null,'/trang-chu')).toBe(true);
  });
});
