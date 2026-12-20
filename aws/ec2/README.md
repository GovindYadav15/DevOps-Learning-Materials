# Static website on EC2

This Terraform configuration creates a small Amazon Linux 2023 EC2 instance,
installs Nginx, copies files from `aws/ec2/site` via a private staging bucket,
and makes the site available over HTTP on port 80. The instance role can only
read objects from that bucket. It creates a VPC, public subnet, internet
gateway, route, and security group. SSH is allowed only from the configured
single IPv4 address (`/32`).

The instance and its public IPv4 address incur AWS charges while running.
Review the price for your chosen region and instance type before applying.

## Deploy with Terraform

Requirements for a real AWS deployment:

- Terraform 1.5 or later
- AWS CLI configured with credentials that can create EC2, VPC, subnet,
  internet gateway, route table, security group, EC2 key pairs, IAM
  role/profile, and S3 bucket/object resources
- Website files in the sibling `aws/ec2/site` directory

Create a new key pair locally. The private key remains on your computer; only
the public key is registered with AWS by Terraform. Do not commit the private
key or share it:

```powershell
New-Item -ItemType Directory -Force "$env:USERPROFILE\.ssh" | Out-Null
ssh-keygen -t ed25519 -C "static-site-ssh" -f "$env:USERPROFILE\.ssh\static-site-ssh"
```

The public key path defaults to
`~/.ssh/static-site-ssh.pub`. Set `ssh_allowed_cidr` to your current public
IPv4 address with `/32`; SSH access is intentionally not opened to the whole
internet. For example:

```powershell
$SSH_CIDR = (Invoke-RestMethod "https://checkip.amazonaws.com").Trim() + "/32"
```

Run Terraform from `aws/ec2/terraform`. From the repository root in PowerShell:

```powershell
Set-Location .\aws\ec2\terraform
terraform init
terraform fmt -check
terraform validate
terraform plan "-var=ssh_allowed_cidr=$SSH_CIDR"
terraform apply "-var=ssh_allowed_cidr=$SSH_CIDR"
```

For real AWS, remove or edit the local `terraform.tfvars` so it does not point
to the emulator, and use an AWS CLI profile or the standard AWS credential
environment variables. Do not put real AWS credentials in a tfvars file.

Review the plan and confirm the apply when prompted. Terraform discovers and
uploads every file under `aws/ec2/site` to a private staging bucket. At boot,
cloud-init installs Nginx and the AWS CLI, then downloads the files using the
instance role. Changing or adding the EC2 key pair requires replacing the
instance; review the plan before applying. Pass `ssh_allowed_cidr` on future
Terraform commands that require input, or set it in the ignored local
`terraform.tfvars`.

Get the deployed URL and test it:

```powershell
terraform output -raw website_url
$url = terraform output -raw website_url
curl.exe $url
```

The URL is the instance's public DNS name over HTTP. Check cloud-init logs on
the instance if the site is not ready shortly after the instance launches:
`/var/log/cloud-init-output.log`.

Connect over SSH using the private key generated above:

```powershell
$PUBLIC_IP = terraform output -raw public_ip
ssh -i "$env:USERPROFILE\.ssh\static-site-ssh" "ec2-user@$PUBLIC_IP"
```

Remove the resources when finished:

```powershell
terraform destroy "-var=ssh_allowed_cidr=$SSH_CIDR"
```

### Use an AWS-compatible emulator

The endpoint below points Terraform at the supplied LocalStack-compatible
emulator. It can validate and simulate AWS API resources, but it does not boot
the EC2 guest OS or run cloud-init. Its EC2 output is therefore not a public,
working website URL. Terraform routes EC2, IAM, S3, S3 Control, and STS API
calls to this endpoint. The local, git-ignored `terraform.tfvars` selects this
emulator and supplies its dummy `test` credentials. On a fresh checkout, copy
`terraform.tfvars.example` to `terraform.tfvars`; never put real credentials
there.

In PowerShell:

```powershell
Set-Location .\aws\ec2\terraform
terraform init
terraform validate
terraform plan "-var=ssh_allowed_cidr=$SSH_CIDR"
```

Only run `terraform apply` against the emulator if you specifically want to
create simulated resources there; it will not deploy a serving website. Run
`terraform destroy "-var=ssh_allowed_cidr=$SSH_CIDR"` while the same endpoint
settings are active to remove those simulated resources.

## Deploy manually with AWS CLI

These commands create the same kind of public web server on real AWS without Terraform.
They assume PowerShell, AWS CLI credentials with the permissions above, and
that you are running them from `aws/ec2`. The temporary SSH rule is restricted
to your current public IP and is removed after copying the site.

### 1. Set variables and find your public IP

```powershell
$REGION = "us-east-1"
$NAME = "static-site-manual"
$MY_IP = (Invoke-RestMethod "https://checkip.amazonaws.com").Trim()
$AZ = aws ec2 describe-availability-zones --region $REGION --query "AvailabilityZones[0].ZoneName" --output text
```

### 2. Create the network

```powershell
$VPC_ID = aws ec2 create-vpc --region $REGION --cidr-block 10.41.0.0/16 --query Vpc.VpcId --output text
aws ec2 modify-vpc-attribute --region $REGION --vpc-id $VPC_ID --enable-dns-support '{"Value":true}'
aws ec2 modify-vpc-attribute --region $REGION --vpc-id $VPC_ID --enable-dns-hostnames '{"Value":true}'

$SUBNET_ID = aws ec2 create-subnet --region $REGION --vpc-id $VPC_ID --cidr-block 10.41.1.0/24 --availability-zone $AZ --query Subnet.SubnetId --output text
aws ec2 modify-subnet-attribute --region $REGION --subnet-id $SUBNET_ID --map-public-ip-on-launch

$IGW_ID = aws ec2 create-internet-gateway --region $REGION --query InternetGateway.InternetGatewayId --output text
aws ec2 attach-internet-gateway --region $REGION --vpc-id $VPC_ID --internet-gateway-id $IGW_ID

$ROUTE_TABLE_ID = aws ec2 create-route-table --region $REGION --vpc-id $VPC_ID --query RouteTable.RouteTableId --output text
aws ec2 create-route --region $REGION --route-table-id $ROUTE_TABLE_ID --destination-cidr-block 0.0.0.0/0 --gateway-id $IGW_ID
$ASSOCIATION_ID = aws ec2 associate-route-table --region $REGION --route-table-id $ROUTE_TABLE_ID --subnet-id $SUBNET_ID --query AssociationId --output text
```

### 3. Create a security group and temporary SSH key

```powershell
$SG_ID = aws ec2 create-security-group --region $REGION --group-name "$NAME-web" --description "HTTP website and temporary personal SSH access" --vpc-id $VPC_ID --query GroupId --output text
aws ec2 authorize-security-group-ingress --region $REGION --group-id $SG_ID --protocol tcp --port 80 --cidr 0.0.0.0/0
aws ec2 authorize-security-group-ingress --region $REGION --group-id $SG_ID --protocol tcp --port 22 --cidr "$MY_IP/32"

$KEY_NAME = "$NAME-key"
$KEY_FILE = "$KEY_NAME.pem"
aws ec2 create-key-pair --region $REGION --key-name $KEY_NAME --query KeyMaterial --output text | Set-Content -Encoding ascii $KEY_FILE
icacls $KEY_FILE /inheritance:r /grant:r "$($env:USERNAME):(R)"
```

Keep the `.pem` file private; do not commit it to source control.

### 4. Launch Amazon Linux and install Nginx

```powershell
$AMI_ID = aws ssm get-parameter --region $REGION --name "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64" --query Parameter.Value --output text
$INSTANCE_ID = aws ec2 run-instances --region $REGION --image-id $AMI_ID --instance-type t3.micro --key-name $KEY_NAME --subnet-id $SUBNET_ID --security-group-ids $SG_ID --query "Instances[0].InstanceId" --output text
aws ec2 wait instance-running --region $REGION --instance-ids $INSTANCE_ID
$PUBLIC_IP = aws ec2 describe-instances --region $REGION --instance-ids $INSTANCE_ID --query "Reservations[0].Instances[0].PublicIpAddress" --output text

ssh -i $KEY_FILE "ec2-user@$PUBLIC_IP" "sudo dnf install -y nginx; sudo systemctl enable --now nginx; mkdir -p /tmp/site"
```

### 5. Copy the site and verify

```powershell
scp -i $KEY_FILE -r .\site "ec2-user@${PUBLIC_IP}:/tmp/"
ssh -i $KEY_FILE "ec2-user@$PUBLIC_IP" "sudo cp -r /tmp/site/. /usr/share/nginx/html/; sudo chown -R nginx:nginx /usr/share/nginx/html"

$URL = "http://$PUBLIC_IP/"
Write-Output $URL
curl.exe $URL
```

### 6. Remove temporary SSH access and clean up

After copying the files, remove the SSH ingress rule:

```powershell
aws ec2 revoke-security-group-ingress --region $REGION --group-id $SG_ID --protocol tcp --port 22 --cidr "$MY_IP/32"
```

When finished, terminate the instance and delete the network resources in this
order:

```powershell
aws ec2 terminate-instances --region $REGION --instance-ids $INSTANCE_ID
aws ec2 wait instance-terminated --region $REGION --instance-ids $INSTANCE_ID
aws ec2 delete-security-group --region $REGION --group-id $SG_ID
aws ec2 disassociate-route-table --region $REGION --association-id $ASSOCIATION_ID
aws ec2 delete-route-table --region $REGION --route-table-id $ROUTE_TABLE_ID
aws ec2 detach-internet-gateway --region $REGION --internet-gateway-id $IGW_ID --vpc-id $VPC_ID
aws ec2 delete-internet-gateway --region $REGION --internet-gateway-id $IGW_ID
aws ec2 delete-subnet --region $REGION --subnet-id $SUBNET_ID
aws ec2 delete-vpc --region $REGION --vpc-id $VPC_ID
aws ec2 delete-key-pair --region $REGION --key-name $KEY_NAME
Remove-Item $KEY_FILE
```
