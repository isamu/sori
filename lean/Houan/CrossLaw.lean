import Houan.Basic

/-!
# 附則で書き換える他の法律と、施行日のかみ合い

日付は `houan/amendments.json` と附則第1条から写したもの（テストで一致を確かめる）。
-/

namespace Houan

/-- 附則第1条: 本則の施行日。第28条だけは令和11年1月1日。 -/
def billStart : Date := 20270401

/-- 本則の規定のうち、他の法律の書き換えを必要とするもの。 -/
inductive Provision where
  /-- 第11条〜第13条（認定と支給。住民票の情報を使う） -/
  | certification
  /-- 第21条1項（国の負担） -/
  | nationalShare
  /-- 第28条（配偶者氏名等の届出。個人番号を書かせ、税務署長から情報をもらう） -/
  | spouseFiling
  /-- 第29条（第一号法定受託事務） -/
  | delegatedDuty
  /-- 支援金の政策と支給を担う国の組織（内閣府の所掌、総合調整本部） -/
  | nationalAdministration
  /-- 附則第5条（支給円滑化特別交付金。支援金の費用を市町村に補う） -/
  | smoothingGrant
  deriving DecidableEq, Repr

def provisionStart : Provision → Date
  | .spouseFiling => article28Start
  | _ => billStart

/-- 附則の書き換え。名前は houan/amendments.json の id。 -/
inductive Amendment where
  | A18 | A19 | A20 | A21 | A25 | A27 | A28
  deriving DecidableEq, Repr

def amendmentStart : Amendment → Date
  | .A20 => 20290101
  | _ => 20270401

/-- どの規定がどの書き換えを必要とするか。 -/
def needs : Provision → List Amendment
  | .certification => [.A21]
  | .nationalShare => [.A19]
  | .spouseFiling => [.A25, .A20]
  | .delegatedDuty => [.A18]
  | .nationalAdministration => [.A27]
  | .smoothingGrant => [.A28]

def allProvisions : List Provision :=
  [.certification, .nationalShare, .spouseFiling, .delegatedDuty, .nationalAdministration, .smoothingGrant]

/-- 規定が施行される日には、それが必要とする書き換えがすべて施行されている。 -/
theorem x1_amendments_in_force_in_time :
    ∀ p ∈ allProvisions, ∀ a ∈ needs p, amendmentStart a ≤ provisionStart p := by decide

/-- 地方税法第747条の5第1項に「税理士法第五十六条」の文言が入る日（e-Gov の版で確かめた日）。 -/
def localTaxTextFrom : Date := 20281211

/-- 附則第20条が書き換える文言は、その施行日にはもう地方税法にある。本則と同じ日に施行していたら、まだない。 -/
theorem x2_local_tax_text_exists_when_needed :
    localTaxTextFrom ≤ amendmentStart .A20 ∧ billStart < localTaxTextFrom := by decide

end Houan
