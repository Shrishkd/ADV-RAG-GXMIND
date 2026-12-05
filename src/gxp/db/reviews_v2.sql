CREATE UNIQUE INDEX review_one_decision ON review(assessment_id);
CREATE TRIGGER review_requires_authorized_reviewer BEFORE INSERT ON review
WHEN NOT EXISTS (
    SELECT 1 FROM user_role JOIN role USING(role_id)
    WHERE user_id=NEW.reviewer_user_id AND name='reviewer'
) OR NOT EXISTS (
    SELECT 1 FROM assessment WHERE assessment_id=NEW.assessment_id AND status='under_review'
) OR EXISTS (
    SELECT 1 FROM review WHERE review_id=NEW.review_id OR assessment_id=NEW.assessment_id
) OR (NEW.decision='accept_with_edits' AND length(trim(coalesce(NEW.edited_text,'')))=0)
BEGIN
    SELECT RAISE(ABORT, 'Expected an authorized first review of a pending assessment');
END;
CREATE TRIGGER review_no_update BEFORE UPDATE ON review
BEGIN
    SELECT RAISE(ABORT, 'Signed reviews are immutable');
END;
CREATE TRIGGER review_no_delete BEFORE DELETE ON review
BEGIN
    SELECT RAISE(ABORT, 'Signed reviews are immutable');
END;
CREATE TRIGGER assessment_final_status BEFORE UPDATE OF status ON assessment
WHEN OLD.status IN ('accepted','rejected','abstained') AND NEW.status!=OLD.status
BEGIN
    SELECT RAISE(ABORT, 'Final assessments cannot be reopened');
END;
