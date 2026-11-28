-- =============================================================================
-- BALKADU · Migration 0010 · Reference data and default configuration
-- Values marked [A] in docs/01-product/PRODUCT_REQUIREMENTS.md are starting points to tune in the pilot.
-- Consent notices and model prices are inserted by the admin console (they need
-- legal text and confirmed vendor prices respectively).
-- =============================================================================

BEGIN;

INSERT INTO content.boards (code, name) VALUES
  ('cbse',   '{"en":"CBSE","hi":"सीबीएसई","mr":"सीबीएसई"}'),
  ('mh_ssc', '{"en":"Maharashtra State Board","hi":"महाराष्ट्र राज्य बोर्ड","mr":"महाराष्ट्र राज्य मंडळ"}'),
  ('icse',   '{"en":"ICSE","hi":"आईसीएसई","mr":"आयसीएसई"}'),
  ('other',  '{"en":"Other","hi":"अन्य","mr":"इतर"}')
ON CONFLICT (code) DO NOTHING;

INSERT INTO content.subjects (code, name, sort_order, is_curiosity) VALUES
  ('maths',      '{"en":"Maths","hi":"गणित","mr":"गणित"}',                 1, false),
  ('science',    '{"en":"Science","hi":"विज्ञान","mr":"विज्ञान"}',            2, false),
  ('space',      '{"en":"Space","hi":"अंतरिक्ष","mr":"अवकाश"}',             10, true),
  ('body',       '{"en":"Human body","hi":"मानव शरीर","mr":"मानवी शरीर"}',    11, true),
  ('nature',     '{"en":"Nature","hi":"प्रकृति","mr":"निसर्ग"}',              12, true),
  ('money',      '{"en":"Money","hi":"पैसा","mr":"पैसा"}',                   13, true),
  ('india',      '{"en":"India","hi":"भारत","mr":"भारत"}',                   14, true),
  ('technology', '{"en":"Technology","hi":"तकनीक","mr":"तंत्रज्ञान"}',         15, true),
  ('general',    '{"en":"General","hi":"सामान्य","mr":"सामान्य"}',            99, true)
ON CONFLICT (code) DO NOTHING;

INSERT INTO content.nodes (kind, code, subject_code, title) VALUES
  ('subject', 'MATH',    'maths',   '{"en":"Maths","hi":"गणित","mr":"गणित"}'),
  ('subject', 'SCIENCE', 'science', '{"en":"Science","hi":"विज्ञान","mr":"विज्ञान"}')
ON CONFLICT (code) DO NOTHING;

-- Badge catalogue (FR-M5-04). Titles in EN; HI/MR added after native review.
INSERT INTO rewards.badges (code, title, description, criteria, art_key, sort_order, bands) VALUES
  ('first_journey',     '{"en":"First journey"}',     '{"en":"Complete your first journey."}',                 '{"type":"journeys_completed","count":1}',       'badge_first_journey', 1,  ARRAY['5-8','9-12','13-17','18+']),
  ('skill_builder',     '{"en":"Skill builder"}',     '{"en":"Master 5 skills."}',                              '{"type":"skills_mastered","count":5}',          'badge_skill_builder', 2,  ARRAY['9-12','13-17','18+']),
  ('skill_master_20',   '{"en":"Skill master"}',      '{"en":"Master 20 skills."}',                             '{"type":"skills_mastered","count":20}',         'badge_skill_master',  3,  ARRAY['9-12','13-17','18+']),
  ('curious_explorer',  '{"en":"Curious explorer"}',  '{"en":"Explore topics in 5 different subjects."}',       '{"type":"distinct_subjects","count":5}',        'badge_curious',       4,  ARRAY['5-8','9-12','13-17','18+']),
  ('comeback_reviewer', '{"en":"Comeback reviewer"}', '{"en":"Review 3 skills that were fading."}',             '{"type":"reviews_completed","count":3}',        'badge_comeback',      5,  ARRAY['9-12','13-17','18+']),
  ('explain_it_pro',    '{"en":"Explain-it pro"}',    '{"en":"Score 3 on 5 explanations."}',                    '{"type":"explain_back_score","score":3,"count":5}', 'badge_explain',   6,  ARRAY['13-17','18+']),
  ('language_explorer', '{"en":"Language explorer"}', '{"en":"Learn in 2 languages."}',                         '{"type":"distinct_languages","count":2}',       'badge_language',      7,  ARRAY['9-12','13-17','18+']),
  ('science_star',      '{"en":"Science star"}',      '{"en":"Master 10 science skills."}',                     '{"type":"skills_mastered","subject":"science","count":10}', 'badge_science', 8, ARRAY['9-12','13-17','18+']),
  ('maths_star',        '{"en":"Maths star"}',        '{"en":"Master 10 maths skills."}',                       '{"type":"skills_mastered","subject":"maths","count":10}',   'badge_maths',   9, ARRAY['9-12','13-17','18+']),
  ('goal_getter',       '{"en":"Goal getter"}',       '{"en":"Reach your weekly goal 4 times."}',               '{"type":"weekly_goals_met","count":4}',         'badge_goal',          10, ARRAY['9-12','13-17','18+']),
  ('ten_journeys',      '{"en":"Ten journeys"}',      '{"en":"Complete 10 journeys."}',                         '{"type":"journeys_completed","count":10}',      'badge_ten',           11, ARRAY['5-8','9-12','13-17','18+']),
  ('sticker_sun',       '{"en":"Sunny sticker"}',     '{"en":"Finish 3 adventures."}',                          '{"type":"journeys_completed","count":3}',       'sticker_sun',         20, ARRAY['5-8']),
  ('sticker_kite',      '{"en":"Kite sticker"}',      '{"en":"Finish 10 adventures."}',                         '{"type":"journeys_completed","count":10}',      'sticker_kite',        21, ARRAY['5-8']),
  ('perfect_practice',  '{"en":"Perfect practice"}',  '{"en":"Get every question right first time in a journey."}', '{"type":"perfect_journey","count":1}',      'badge_perfect',       12, ARRAY['9-12','13-17','18+']),
  ('family_learner',    '{"en":"Family learner"}',    '{"en":"A parent completes a journey too."}',             '{"type":"parent_journey","count":1}',           'badge_family',        13, ARRAY['18+'])
ON CONFLICT (code) DO NOTHING;

-- Runtime configuration defaults (PRD §4.1, §7) [A]
INSERT INTO platform.config (key, value, description) VALUES
  ('rewards.daily_xp_cap',          '300',  'BR-RWD-2'),
  ('quota.followups.9-12.default',  '5',    'Daily AI follow-ups, 9–12 default'),
  ('quota.followups.9-12.max',      '10',   'Band cap, 9–12'),
  ('quota.followups.13-17.default', '5',    'Daily AI follow-ups, 13–17 default'),
  ('quota.followups.13-17.max',     '15',   'Band cap, 13–17'),
  ('quota.followups.adult.free',      '5',    'Free tier, adults'),
  ('quota.generations.9-12',        '2',    'New journeys per day'),
  ('quota.generations.13-17',       '3',    'New journeys per day'),
  ('quota.generations.adult',         '3',    'New journeys per day'),
  ('time.default_minutes.5-8',      '30',   'Default daily time limit'),
  ('time.default_minutes.9-12',     '60',   'Default daily time limit'),
  ('mastery.mastered_threshold',    '80',   'FR-M4-05'),
  ('mastery.fading_after_days',     '21',   'FR-M4-05'),
  ('library.similarity_threshold',  '0.82', 'Cosine similarity to serve a library journey [A: tune in Phase 6]'),
  ('ai.fx_usd_inr',                 '85',   'FX used for cost_inr until a rate feed exists')
ON CONFLICT (key) DO NOTHING;

INSERT INTO metering.budgets (scope, scope_key, period, limit_inr, action_at_limit) VALUES
  ('global', '*', 'day',   1000,  'library_only'),
  ('global', '*', 'month', 25000, 'library_only')
ON CONFLICT DO NOTHING;

COMMIT;
