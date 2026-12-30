// Read source text from stdin. Roslyn binds names without loading or executing project code.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

class Architecture
{
    static string Name(INamedTypeSymbol symbol)
    {
        while (symbol.ContainingType != null) symbol = symbol.ContainingType;
        return symbol.OriginalDefinition.ToDisplayString();
    }

    static int Lines(SyntaxNode node)
    {
        var span = node.GetLocation().GetLineSpan();
        return span.EndLinePosition.Line - span.StartLinePosition.Line + 1;
    }

    static int Main()
    {
        var sources = JsonSerializer.Deserialize<Dictionary<string, string>>(Console.In.ReadToEnd());
        var edges = new HashSet<(string, string)>();
        var warnings = new SortedSet<string>();
        var options = new CSharpParseOptions(LanguageVersion.Latest,
            preprocessorSymbols: new[] { "UNITY_EDITOR", "UNITY_INCLUDE_TESTS" });
        var trees = sources.Select(pair => CSharpSyntaxTree.ParseText(pair.Value, options, pair.Key)).ToList();
        var compilation = CSharpCompilation.Create("Inspect", trees,
            new[] { MetadataReference.CreateFromFile(typeof(object).Assembly.Location) });
        foreach (var tree in trees)
        {
            var error = tree.GetDiagnostics().FirstOrDefault(d => d.Severity == DiagnosticSeverity.Error);
            if (error != null)
            {
                Console.Error.WriteLine(error);
                return 2;
            }
            var model = compilation.GetSemanticModel(tree);
            var types = tree.GetRoot().DescendantNodes().OfType<BaseTypeDeclarationSyntax>()
                .Where(t => !(t.Parent is BaseTypeDeclarationSyntax)).ToList();
            if (types.Count > 1) warnings.Add($"{tree.FilePath}: {types.Count} top-level types");
            foreach (var type in types)
            {
                var owner = Name(model.GetDeclaredSymbol(type));
                foreach (var node in type.DescendantNodes().OfType<SimpleNameSyntax>())
                {
                    var symbol = model.GetSymbolInfo(node).Symbol;
                    var target = symbol as INamedTypeSymbol ?? symbol?.ContainingType;
                    if (target == null || !target.Locations.Any(l => l.IsInSource)) continue;
                    string name = Name(target);
                    if (owner != name) edges.Add((owner, name));
                }
                foreach (var method in type.DescendantNodes().OfType<BaseMethodDeclarationSyntax>())
                {
                    if (Lines(method) <= 50) continue;
                    var label = model.GetDeclaredSymbol(method)?.ToDisplayString();
                    warnings.Add($"{tree.FilePath}: {label} spans {Lines(method)} lines");
                }
            }
        }
        Console.Write(JsonSerializer.Serialize(new {
            edges = edges.Select(e => new[] {e.Item1, e.Item2}), warnings
        }));
        return 0;
    }
}
