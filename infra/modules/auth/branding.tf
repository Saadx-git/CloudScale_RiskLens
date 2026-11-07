# Managed login (v2) theme: dark terminal look matching frontend/tailwind.config.js.
# Colours (assets/branding-settings.json) are RRGGBBAA hex. Cognito merges partial settings onto its defaults but rejects unknown properties.

resource "aws_cognito_managed_login_branding" "web" {
  user_pool_id = aws_cognito_user_pool.main.id
  client_id    = aws_cognito_user_pool_client.web.id

  asset {
    category   = "FORM_LOGO"
    color_mode = "DARK"
    extension  = "PNG"
    bytes      = filebase64("${path.module}/assets/logo.png")
  }
  asset {
    category   = "FAVICON_ICO"
    color_mode = "DARK"
    extension  = "ICO"
    bytes      = filebase64("${path.module}/assets/favicon.ico")
  }

  # colours are RRGGBBAA hex; the JSON keeps only properties Cognito accepts (it rejects unknown ones)
  settings = file("${path.module}/assets/branding-settings.json")

  # The domain must be on managed login v2 before a style can be created.
  depends_on = [aws_cognito_user_pool_domain.main]
}
