<?php
session_start();
session_destroy();
header("Location: ../../page_privada/login.php");
exit;
?>
