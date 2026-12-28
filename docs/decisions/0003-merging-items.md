# 3. Reports and items are separate, and merging keeps both

**Problem.** A driver calls twice about one object, which creates the codes F-71 and F-82. If each code
could be reserved, two passengers would be promised the same object. An operator may also reserve through
a page that was opened before the merge.

**Decision.** A report describes a call, and an item is the physical object. Reservations belong to the
item. Merging moves the reports to one item and marks the other as merged. It is never deleted.

Computed columns such as `reservations.live_item_is_merged` are always `false` for a live reservation. A
foreign key on that column and the item therefore accepts only an item that is not merged. This refuses
a late reservation, a chain of merges and a cycle, without a trigger.

**Not chosen**

- **A status on the report.** Two reports of one object could then disagree.
- **Deleting the duplicate.** Its code would stop working and its history would be lost.
- **A trigger that looks up the item.** It must also lock it, and forgetting that is easy to miss.

**Cost.** Three columns exist only for this rule. Undoing a merge is not a feature, but
`original_item_id` keeps where each report started.

**Proof.** `test_stale_page_cannot_reserve_a_merged_item`,
`test_reservation_waits_for_a_merge_and_then_fails` and `test_opposite_merges_never_form_a_cycle`.
