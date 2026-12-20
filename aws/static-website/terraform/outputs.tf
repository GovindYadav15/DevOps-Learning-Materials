output "website_url" {
  value = "${var.endpoint}/${aws_s3_bucket.site.id}/index.html"
}

output "uploaded_files" {
  value = keys(aws_s3_object.files)
}