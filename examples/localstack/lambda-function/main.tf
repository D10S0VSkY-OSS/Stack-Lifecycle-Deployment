resource "aws_iam_role" "lambda" {
  name = "${var.function_name}-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

# LocalStack runs Lambda functions in Docker: enable this only when the
# localstack container can reach a Docker daemon (it can't in the default overlay).
resource "aws_lambda_function" "this" {
  count         = var.create_function ? 1 : 0
  function_name = var.function_name
  role          = aws_iam_role.lambda.arn
  runtime       = "python3.12"
  handler       = "handler.handler"
  # Committed zip: avoids the archive provider (one less download).
  filename         = "${path.module}/handler.zip"
  source_code_hash = filebase64sha256("${path.module}/handler.zip")
}

output "role_arn" {
  value = aws_iam_role.lambda.arn
}

output "function_arn" {
  value = one(aws_lambda_function.this[*].arn)
}
