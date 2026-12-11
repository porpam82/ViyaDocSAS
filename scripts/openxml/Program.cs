using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using DocumentFormat.OpenXml;
using DocumentFormat.OpenXml.Packaging;
using DocumentFormat.OpenXml.Validation;

if (args.Length != 3) throw new ArgumentException("Input DOCX, output JSON and Office format required");
var source = Path.GetFullPath(args[0]);
var output = Path.GetFullPath(args[1]);
var target = Enum.Parse<FileFormatVersions>(args[2]);
var before = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(source))).ToLowerInvariant();
var timer = Stopwatch.StartNew();
var errors = new List<object>();
using (var document = WordprocessingDocument.Open(source, false, new OpenSettings { AutoSave = false }))
{
    var validator = new OpenXmlValidator(target) { MaxNumberOfErrors = 0 };
    foreach (var error in validator.Validate(document))
        errors.Add(new {
            id = error.Id,
            error_type = error.ErrorType.ToString(),
            part = error.Part?.Uri.ToString(),
            path = error.Path?.XPath,
            element = error.Node?.LocalName,
            element_namespace = error.Node?.NamespaceUri,
            description = error.Description,
            related_part = error.RelatedPart?.Uri.ToString(),
            related_node = error.RelatedNode?.LocalName
        });
}
var after = Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(source))).ToLowerInvariant();
if (before != after) throw new InvalidOperationException("Validator modified its input");
var result = new {
    schema = "microsoft-openxml-validation-v1", source, sha256 = before,
    bytes = new FileInfo(source).Length, target = target.ToString(),
    validator = "Microsoft DocumentFormat.OpenXml 3.5.1",
    native_word_tested = false, source_unchanged = true,
    error_count = errors.Count, seconds = timer.Elapsed.TotalSeconds, errors
};
File.WriteAllText(output, JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true }));
Console.WriteLine(JsonSerializer.Serialize(new { error_count = errors.Count, target = target.ToString(), seconds = timer.Elapsed.TotalSeconds, output }));
Environment.ExitCode = errors.Count == 0 ? 0 : 1;
