# Classic hosted UI (managed_login_version 1): only the documented *-customizable classes are honoured.
resource "aws_cognito_user_pool_ui_customization" "main" {
  user_pool_id = aws_cognito_user_pool.main.id
  client_id    = aws_cognito_user_pool_client.web.id # per-client; "ALL" would also work
  image_file   = filebase64("${path.module}/assets/logo.png")
  css          = <<-CSS
    .background-customizable { background-color: #0f2a43; }
    .banner-customizable { background-color: #ffffff; padding: 20px; border-bottom: 3px solid #0b6b5c; }
    .logo-customizable { max-width: 80%; max-height: 90px; }
    .label-customizable { color: #16202e; font-weight: 600; }
    .textDescription-customizable { color: #16202e; font-size: 16px; }
    .legalText-customizable { color: #5b6778; font-size: 12px; }
    .idpDescription-customizable { color: #16202e; }
    .redirect-customizable { color: #0b6b5c; font-weight: 600; }
    .inputField-customizable { border: 1px solid #5b6778; border-radius: 6px; color: #16202e; height: 40px; }
    .inputField-customizable:focus { border-color: #0b6b5c; outline: 2px solid #2fc0a6; }
    .submitButton-customizable { background-color: #0b6b5c; color: #ffffff; border-radius: 8px; font-weight: 600; height: 42px; }
    .submitButton-customizable:hover { background-color: #095447; }
    .errorMessage-customizable { background-color: #fdecea; color: #8a1c14; border: 1px solid #e0a39d; }
    .passwordCheck-valid-customizable { color: #0b6b5c; }
    .passwordCheck-notValid-customizable { color: #8a1c14; }
  CSS
}
