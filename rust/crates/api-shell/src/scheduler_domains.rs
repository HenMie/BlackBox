pub const BACKUP_CRON_SCHEDULER_DOMAIN: &str = "backup_cron";
pub const MOMENTS_CRON_SCHEDULER_DOMAIN: &str = "moments_cron";
pub const DIARY_CRON_SCHEDULER_DOMAIN: &str = "diary_cron";

pub const SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS: [&str; 3] = [
    BACKUP_CRON_SCHEDULER_DOMAIN,
    MOMENTS_CRON_SCHEDULER_DOMAIN,
    DIARY_CRON_SCHEDULER_DOMAIN,
];

#[cfg(test)]
mod tests {
    use super::{
        BACKUP_CRON_SCHEDULER_DOMAIN, DIARY_CRON_SCHEDULER_DOMAIN, MOMENTS_CRON_SCHEDULER_DOMAIN,
        SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS,
    };

    #[test]
    fn scheduler_domain_constants_keep_expected_supported_order() {
        assert_eq!(
            SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS,
            [
                BACKUP_CRON_SCHEDULER_DOMAIN,
                MOMENTS_CRON_SCHEDULER_DOMAIN,
                DIARY_CRON_SCHEDULER_DOMAIN,
            ]
        );
    }
}
