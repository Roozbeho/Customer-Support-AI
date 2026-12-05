import ts from "typescript";

function endpointTexts(node, resolveVariable, depth = 0) {
  if (!node || depth > 4) return [];
  const recur = (child) => endpointTexts(child, resolveVariable, depth + 1);
  if (ts.isStringLiteral(node)) return [node.text.split("?")[0]];
  if (ts.isTemplateExpression(node)) {
    const substitutions = node.templateSpans.map((span) => span.literal.text);
    const leading = node.head.text;
    if (!leading && node.templateSpans[0]) {
      const prefix = recur(node.templateSpans[0].expression);
      if (prefix.length)
        return prefix.map(
          (path) =>
            path +
            substitutions[0] +
            substitutions
              .slice(1)
              .map((suffix) => "{param}" + suffix)
              .join(""),
        );
    }
    return [
      (
        leading + substitutions.map((suffix) => "{param}" + suffix).join("")
      ).split("?")[0],
    ];
  }
  if (ts.isIdentifier(node)) return recur(resolveVariable(node.text));
  if (ts.isConditionalExpression(node))
    return [...recur(node.whenTrue), ...recur(node.whenFalse)];
  if (
    ts.isCallExpression(node) &&
    /^(endpoint|historyPath)$/.test(node.expression.getText())
  ) {
    return recur(node.arguments[0]);
  }
  if (
    ts.isCallExpression(node) &&
    /^(registrationStatusPath|registrationAbandonmentPath)$/.test(
      node.expression.getText(),
    )
  ) {
    const binding = resolveVariable(node.expression.getText());
    if (binding) return recur(binding);
  }
  return [];
}

export function scanTypeScript(file, source) {
  const tree = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true);
  const definitions = [],
    usages = [],
    pages = [],
    unknown = [];
  const localConstants = new Map();
  function constant(owner, name) {
    let scope = owner;
    while (scope) {
      const value = localConstants.get(scope + ":" + name);
      if (value) return value;
      scope = scope.split(".").slice(0, -1).join(".");
    }
    return localConstants.get(":" + name);
  }
  const line = (node) =>
    tree.getLineAndCharacterOfPosition(node.getStart(tree)).line + 1;
  const safeType = (node) =>
    node && /^[\w\s[\]<>.,:&?|{}()=]+$/.test(node.getText(tree))
      ? node.getText(tree).slice(0, 180)
      : undefined;
  const recordImport = (owner, ref, specifier, node, imported) =>
    usages.push({
      kind: "import",
      owner,
      ref,
      base: specifier,
      imported,
      line: line(node),
    });

  function visit(node, owner = "") {
    if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) {
      if (!node.moduleSpecifier || !ts.isStringLiteral(node.moduleSpecifier))
        return;
      const base = node.moduleSpecifier.text;
      const clause = node.importClause;
      recordImport(owner, clause?.name?.text ?? "", base, node, "default");
      const bindings = clause?.namedBindings;
      if (bindings && ts.isNamedImports(bindings)) {
        for (const binding of bindings.elements) {
          recordImport(
            owner,
            binding.name.text,
            base,
            node,
            binding.propertyName?.text ?? binding.name.text,
          );
        }
      } else if (bindings)
        recordImport(owner, bindings.name.text, base, node, "*");
    }
    const value = ts.isVariableDeclaration(node) ? node.initializer : node;
    const named = node.name && ts.isIdentifier(node.name);
    if (
      named &&
      ts.isVariableDeclaration(node) &&
      value &&
      node.parent.flags & ts.NodeFlags.Const
    ) {
      localConstants.set(owner + ":" + node.name.text, value);
    }
    if (
      named &&
      (ts.isFunctionDeclaration(node) ||
        ts.isClassDeclaration(node) ||
        ts.isInterfaceDeclaration(node) ||
        ts.isTypeAliasDeclaration(node) ||
        ts.isMethodDeclaration(node) ||
        (ts.isVariableDeclaration(node) &&
          value &&
          (ts.isArrowFunction(value) ||
            ts.isFunctionExpression(value) ||
            (ts.isCallExpression(value) &&
              /^(lazy|createContext|createStore)$/.test(
                value.expression.getText(tree),
              )))))
    ) {
      const short = node.name.text;
      const name = [owner, short].filter(Boolean).join(".");
      const isClass = ts.isClassDeclaration(node);
      const isType =
        ts.isInterfaceDeclaration(node) || ts.isTypeAliasDeclaration(node);
      const type = isClass
        ? "class"
        : isType
          ? "model"
          : /^use[A-Z]/.test(short)
            ? "hook"
            : /^\p{Lu}/u.test(short) && /\.tsx$/.test(file)
              ? "component"
              : "function";
      definitions.push({
        name,
        short,
        owner,
        type,
        line: line(node),
        end: tree.getLineAndCharacterOfPosition(node.end).line + 1,
        defaultExport: node.modifiers?.some(
          (part) => part.kind === ts.SyntaxKind.DefaultKeyword,
        ),
        params: value.parameters?.map((p) => ({
          name: ts.isIdentifier(p.name) ? p.name.text : "{…}",
          type: safeType(p.type),
        })),
        returns: safeType(value.type),
        bases:
          node.heritageClauses?.flatMap((clause) =>
            clause.types.map((base) => base.expression.getText(tree)),
          ) ?? [],
      });
      owner = name;
    }
    if (ts.isCallExpression(node)) {
      const ref = node.expression.getText(tree);
      if (/^[\w.]+$/.test(ref))
        usages.push({ kind: "call", owner, ref, line: line(node) });
      if (
        node.expression.kind === ts.SyntaxKind.ImportKeyword &&
        node.arguments[0] &&
        ts.isStringLiteral(node.arguments[0])
      ) {
        recordImport(
          owner,
          owner.split(".").at(-1),
          node.arguments[0].text,
          node,
          "default",
        );
      }
      const xhr =
        /^(xhr|request)\.open$/.test(ref) &&
        node.arguments[0] &&
        ts.isStringLiteral(node.arguments[0]);
      const client =
        /^(api|session\.api|cleanupApi|fetch|useApiQuery|useSelector)$/.test(
          ref,
        );
      if (xhr || client) {
        const first = node.arguments[xhr ? 1 : 0];
        const paths = [
          ...new Set(endpointTexts(first, (name) => constant(owner, name))),
        ].filter(
          (path) =>
            /^\/api\/v\d+\/[\w/{}.:\-]+$/.test(path) &&
            !path.includes("{param}{param}"),
        );
        const options = node.arguments[1];
        const method =
          options &&
          ts.isObjectLiteralExpression(options) &&
          options.properties.find((p) => p.name?.getText(tree) === "method");
        const verb = xhr
          ? node.arguments[0].text
          : method?.initializer && ts.isStringLiteral(method.initializer)
            ? method.initializer.text
            : "GET";
        for (const path of paths)
          usages.push({
            kind: "http",
            owner,
            ref: path.replace(/\{[^}]+\}/g, "{param}"),
            method: verb,
            inferred: !!first && !ts.isStringLiteral(first),
            line: line(node),
          });
        if (!paths.length && first)
          unknown.push({
            line: line(node),
            owner,
            kind: "Computed HTTP target",
          });
      }
    }
    if (ts.isJsxSelfClosingElement(node) || ts.isJsxOpeningElement(node)) {
      const tag = node.tagName.getText(tree);
      if (/^[A-Z][\w.]+$/.test(tag))
        usages.push({ kind: "renders", owner, ref: tag, line: line(node) });
      if (tag === "Route") {
        const attrs = node.attributes.properties.filter(ts.isJsxAttribute);
        const path = attrs.find(
          (p) => p.name.getText(tree) === "path",
        )?.initializer;
        const element = attrs.find(
          (p) => p.name.getText(tree) === "element",
        )?.initializer;
        const parts = [];
        const capabilities = [];
        const jsx = (child) => {
          if (
            ts.isJsxSelfClosingElement(child) ||
            ts.isJsxOpeningElement(child)
          ) {
            const name = child.tagName.getText(tree);
            if (/^[A-Z][\w.]+$/.test(name)) parts.push(name);
            const capability = child.attributes.properties.find(
              (p) =>
                ts.isJsxAttribute(p) && p.name.getText(tree) === "capability",
            );
            if (
              capability?.initializer &&
              ts.isStringLiteral(capability.initializer) &&
              /^[a-z]+$/.test(capability.initializer.text)
            ) {
              capabilities.push(capability.initializer.text);
            }
          }
          ts.forEachChild(child, jsx);
        };
        if (element) jsx(element);
        let cursor = node.parent;
        const parents = [];
        while (cursor && !ts.isSourceFile(cursor)) {
          if (
            ts.isJsxElement(cursor) &&
            cursor.openingElement !== node &&
            cursor.openingElement.tagName.getText(tree) === "Route"
          ) {
            parents.push(line(cursor.openingElement));
          }
          cursor = cursor.parent;
        }
        pages.push({
          owner,
          line: line(node),
          parents,
          parts,
          capabilities,
          path:
            path && ts.isStringLiteral(path) && /^[\w/:-]+$/.test(path.text)
              ? path.text
              : attrs.some((p) => p.name.getText(tree) === "index")
                ? "/"
                : null,
        });
      }
    }
    ts.forEachChild(node, (child) => visit(child, owner));
  }
  visit(tree);
  return {
    definitions,
    usages,
    pages,
    unknown,
    errors: tree.parseDiagnostics.map((d) => ({
      line: tree.getLineAndCharacterOfPosition(d.start ?? 0).line + 1,
      code: d.code,
    })),
  };
}
