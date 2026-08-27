-- 动态(moments)评论身份归因:评论写入时带上当前身份的 user_profile_id。
-- 身份被删除后评论保留,归因字段清空(ON DELETE SET NULL)。

ALTER TABLE ONLY public.ai_moment_interactions
    ADD COLUMN user_profile_id uuid;

ALTER TABLE ONLY public.ai_moment_interactions
    ADD CONSTRAINT ai_moment_interactions_user_profile_id_fkey
    FOREIGN KEY (user_profile_id) REFERENCES public.user_profiles(id) ON DELETE SET NULL;

CREATE INDEX ix_ai_moment_interactions_user_profile_id
    ON public.ai_moment_interactions USING btree (user_profile_id);
