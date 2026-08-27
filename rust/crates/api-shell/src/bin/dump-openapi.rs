use blackbox_api_shell::public_api::openapi::ApiDoc;
use utoipa::OpenApi;

fn main() {
    let json = ApiDoc::openapi()
        .to_json()
        .expect("OpenAPI document should serialize to JSON");
    match std::env::args().nth(1) {
        Some(path) => {
            std::fs::write(&path, format!("{json}\n")).expect("output file should be writable")
        }
        None => println!("{json}"),
    }
}
